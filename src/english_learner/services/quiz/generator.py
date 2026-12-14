"""阅读检测出题：两轮出题、题型 / 角度抽样、题目审核与选项打乱。

从 `ReadingQuizService` 拆出：这里只负责“把题目稳定地生成出来”，
不关心作答、判分、等级与落库。`ReadingQuizService` 保留同名门面方法，
旧调用与测试不需要改 import 路径。
"""

from __future__ import annotations

import logging
import random
from collections.abc import Callable, Sequence
from typing import TypeVar

from ...models.entities import Article, QuizQuestion
from ...storage.repositories import QuizRepo
from ..ai_client import AIError
from ..ai_protocol import TextCompleter
from ..json_utils import JsonParseError
from ..learner_memory import LearnerMemory, load_memory
from ..prompts import (
    PROMPT_VERSION,
    QUIZ_ANGLE_HINTS,
    QUIZ_BOUNDARY_TYPE_KEYS,
    QUIZ_QUESTION_TYPES,
    QUIZ_STAGE_ONE_BUCKETS,
    QuizQuestionType,
    build_question_review_messages,
    build_quiz_stage_one_messages,
    build_quiz_stage_two_messages,
)
from ..quiz_calibration import skill_stats
from .constants import (
    _MEMORY_ERROR_SKILLS,
    _PRODUCTION_SKILLS,
    AVOID_STEM_CHARS,
    AVOID_STEM_LIMIT,
    AVOID_STEM_QUIZ_LIMIT,
    QUESTION_REVIEW_MAX_TOKENS,
    STAGE_ONE_CHOICE_COUNT,
    STAGE_ONE_MAX_TOKENS,
    STAGE_TWO_CHOICE_COUNT,
    STAGE_TWO_MAX_TOKENS,
    STAGE_TWO_PRODUCTION_COUNT,
    WEAK_SKILL_LIMIT,
    WEAK_SKILL_MAX_ACCURACY,
    WEAK_SKILL_MIN_SAMPLES,
)
from .models import InvalidQuizError
from .parsing import (
    parse_question_review,
    parse_stage_one_questions,
    parse_stage_two_questions,
    shuffle_question_options,
)

logger = logging.getLogger(__name__)

_T = TypeVar("_T")


class QuizGenerator:
    """出题编排：题型抽样、prompt、审核、校验与重试。"""

    def __init__(
        self,
        client: TextCompleter,
        quiz_repo: QuizRepo,
        *,
        shuffle_options: bool = True,
        rng: random.Random | None = None,
        memory_provider: Callable[[], LearnerMemory] | None = None,
    ) -> None:
        self._client = client
        self._quizzes = quiz_repo
        self._shuffle_options = shuffle_options
        self._rng = rng
        self._memory_provider = memory_provider

    def generate_stage_one(self, article: Article, level: str) -> tuple[QuizQuestion, ...]:
        """生成第一轮 3 道当前等级题；校验/审核失败时带原因重试一次。"""
        weak_skills = self.weak_skills()
        # 题型 / 角度只抽一次：重试时保持同一份出题计划，让 repair_note 针对
        # 同一组题型修正，而不是换一套题重新赌运气。
        question_types = self.pick_stage_one_types()
        angle = self.pick_angle()
        avoid_stems = self.avoid_stems(article.id)
        last_reason = ""
        for attempt in range(2):
            messages = build_quiz_stage_one_messages(
                article,
                level,
                STAGE_ONE_CHOICE_COUNT,
                weak_skills=weak_skills,
                repair_note=last_reason if attempt else "",
                question_types=question_types,
                angle=angle,
                avoid_stems=avoid_stems,
            )
            logger.info(
                "阅读检测第一轮 prompt=%s level=%s attempt=%s weak=%s "
                "types=%s angle=%s avoid=%s article=%s",
                PROMPT_VERSION,
                level,
                attempt + 1,
                weak_skills,
                [item.key for item in question_types],
                angle,
                len(avoid_stems),
                article.title,
            )
            text = self._client.complete_json(
                messages,
                temperature=0.6 if attempt == 0 else 0.85,
                max_tokens=STAGE_ONE_MAX_TOKENS,
                task="阅读检测·第一轮出题",
            )
            try:
                questions = parse_stage_one_questions(text, level)
            except InvalidQuizError as exc:
                last_reason = str(exc)
                logger.warning("第一轮题目未通过校验（第 %s 次）：%s", attempt + 1, exc)
                continue
            reviewed = self.review_questions(article, questions)
            if len(reviewed) >= STAGE_ONE_CHOICE_COUNT:
                return self.shuffle_batch(reviewed[:STAGE_ONE_CHOICE_COUNT])
            last_reason = (
                f"上一次审核后只剩 {len(reviewed)} 道有效题；"
                "请避免答案不唯一、答案与文章矛盾或超出文章的题目"
            )
            logger.warning("第一轮题目审核后不足（第 %s 次）：%s", attempt + 1, last_reason)
        raise AIError(
            "AI 出的题目没有通过校验",
            f"最后一次原因：{last_reason}。可以重试，或换一个更稳定的模型。",
            retryable=True,
            kind="format",
        )

    def generate_stage_two(
        self,
        article: Article,
        level: str,
        target_level: str,
        *,
        previous: Sequence[QuizQuestion] = (),
    ) -> tuple[QuizQuestion, ...]:
        """生成第二轮 2 道边界题 + 2 道英译中题；校验/审核失败时带原因重试一次。

        `previous` 是第一轮刚出的题：把题干并入避让列表，避免第二轮把同一道
        题换个说法再问一遍。
        """
        weak_skills = self.weak_skills()
        question_types = self.pick_boundary_types(STAGE_TWO_CHOICE_COUNT)
        angle = self.pick_angle()
        # 第一轮题干优先：同一篇文章里重复问法的观感最差。
        previous_stems = tuple(
            (question.prompt or "").strip()[:AVOID_STEM_CHARS]
            for question in previous
            if (question.prompt or "").strip()
        )
        avoid_stems = tuple(dict.fromkeys(previous_stems + self.avoid_stems(article.id)))[
            :AVOID_STEM_LIMIT
        ]
        last_reason = ""
        for attempt in range(2):
            messages = build_quiz_stage_two_messages(
                article,
                level,
                target_level,
                weak_skills=weak_skills,
                repair_note=last_reason if attempt else "",
                question_types=question_types,
                angle=angle,
                avoid_stems=avoid_stems,
            )
            logger.info(
                "阅读检测第二轮 prompt=%s level=%s target=%s attempt=%s weak=%s "
                "types=%s angle=%s avoid=%s article=%s",
                PROMPT_VERSION,
                level,
                target_level,
                attempt + 1,
                weak_skills,
                [item.key for item in question_types],
                angle,
                len(avoid_stems),
                article.title,
            )
            text = self._client.complete_json(
                messages,
                temperature=0.6 if attempt == 0 else 0.85,
                max_tokens=STAGE_TWO_MAX_TOKENS,
                task="阅读检测·第二轮出题",
            )
            try:
                questions = parse_stage_two_questions(text, level, target_level)
            except InvalidQuizError as exc:
                last_reason = str(exc)
                logger.warning("第二轮题目未通过校验（第 %s 次）：%s", attempt + 1, exc)
                continue
            reviewed = self.review_questions(article, questions)
            choices = [question for question in reviewed if not question.is_short]
            productions = [question for question in reviewed if question.is_short]
            if (
                len(choices) >= STAGE_TWO_CHOICE_COUNT
                and len(productions) >= STAGE_TWO_PRODUCTION_COUNT
            ):
                batch = choices[:STAGE_TWO_CHOICE_COUNT] + productions[:STAGE_TWO_PRODUCTION_COUNT]
                return self.shuffle_batch(tuple(batch))
            last_reason = (
                f"上一次审核后选择题 {len(choices)} 道、产出题 {len(productions)} 道，数量不足；"
                "请确保选择题答案唯一、产出题可作答"
            )
            logger.warning("第二轮题目审核后不足（第 %s 次）：%s", attempt + 1, last_reason)
        raise AIError(
            "AI 出的第二轮题目没有通过校验",
            f"最后一次原因：{last_reason}。可以重试，或换一个更稳定的模型。",
            retryable=True,
            kind="format",
        )

    # ------------------------------------------------------------ 抽样 / 避让
    def pick_stage_one_types(self) -> tuple[QuizQuestionType, ...]:
        """第一轮：每个桶各抽一个，保证全局 / 细节 / 推断都覆盖且跨天变化。"""
        chosen: list[QuizQuestionType] = []
        for bucket in QUIZ_STAGE_ONE_BUCKETS:
            candidates = [item for item in QUIZ_QUESTION_TYPES if item.bucket == bucket]
            if candidates:
                chosen.append(self._choice(candidates))
        return tuple(chosen)

    def pick_boundary_types(self, count: int) -> tuple[QuizQuestionType, ...]:
        """第二轮：从边界题型里抽两个不同类型，尽量分属不同桶。

        第一轮的题型 key 没有落库，做不到“题型完全不重复”；第一轮题干会
        通过 `avoid_stems` 进入 prompt，避免同一道题再问一遍。
        """
        pool = [item for item in QUIZ_QUESTION_TYPES if item.key in QUIZ_BOUNDARY_TYPE_KEYS]
        chosen: list[QuizQuestionType] = []
        buckets: set[str] = set()
        while len(chosen) < count:
            candidates = [
                item for item in pool if item not in chosen and item.bucket not in buckets
            ]
            if not candidates:
                candidates = [item for item in pool if item not in chosen]
            if not candidates:
                break
            item = self._choice(candidates)
            chosen.append(item)
            buckets.add(item.bucket)
        return tuple(chosen)

    def pick_angle(self) -> str:
        """随机选一个设问侧重，让题干措辞本身产生差异。"""
        return self._choice(QUIZ_ANGLE_HINTS)

    def avoid_stems(self, article_id: int | None) -> tuple[str, ...]:
        """最近几套题的英文题干，喂回出题 prompt 防止反复用同样的问法。"""
        stems: list[str] = []
        for quiz in self._quizzes.list_recent_with_questions(
            AVOID_STEM_QUIZ_LIMIT,
            exclude_article_id=article_id,
        ):
            for question in quiz.choice_questions:
                stem = (question.prompt or "").strip()[:AVOID_STEM_CHARS]
                # 先截断再去重：两条长题干可能前 100 字符相同，用原串比较会漏掉。
                if stem and stem not in stems:
                    stems.append(stem)
        return tuple(stems[:AVOID_STEM_LIMIT])

    def shuffle_batch(
        self,
        questions: tuple[QuizQuestion, ...],
    ) -> tuple[QuizQuestion, ...]:
        if not self._shuffle_options:
            return questions
        return tuple(shuffle_question_options(question, self._rng) for question in questions)

    def weak_skills(self) -> tuple[str, ...]:
        """最近几次正式检测的低正确率技能 + 学习者记忆里的近期错因，喂给出题 prompt。

        样本太少（少于 WEAK_SKILL_MIN_SAMPLES）不参与，避免一次失误被当成长期弱点；
        M5.2 起把 `level_evidence.error_types` 的 Top2 也并进来——检测样本少时，
        记忆里的错因仍能提示模型该覆盖哪些技能。
        """
        weak: list[str] = []
        recent = self._quizzes.list_recent_completed_with_titles(limit=8)
        quizzes = [quiz for quiz, _ in recent if not quiz.practice_mode]
        if quizzes:
            stats = skill_stats(quizzes)
            weak = [
                stat.skill
                for stat in stats
                if stat.skill
                and stat.skill != "unknown"
                and stat.skill.lower() not in _PRODUCTION_SKILLS
                and stat.total >= WEAK_SKILL_MIN_SAMPLES
                and stat.accuracy < WEAK_SKILL_MAX_ACCURACY
            ]

        memory = load_memory(self._memory_provider)
        existing = {item.strip().lower() for item in weak}
        for item in memory.error_types:
            key = item.strip().lower()
            if key in _MEMORY_ERROR_SKILLS and key not in existing:
                weak.append(key)
                existing.add(key)
        return tuple(weak[:WEAK_SKILL_LIMIT])

    def review_questions(
        self,
        article: Article,
        questions: tuple[QuizQuestion, ...],
    ) -> tuple[QuizQuestion, ...]:
        """题目审核 pass：返回剔除不合格题后的结果。

        审核本身失败（网络/JSON）时保留原题，不能因为审核模型抽风就让检测不可用。
        """
        if not questions:
            return questions
        messages = build_question_review_messages(article, questions)
        expected = tuple(
            None if question.is_short else question.answer_index for question in questions
        )
        try:
            text = self._client.complete_json(
                messages,
                temperature=0.1,
                max_tokens=QUESTION_REVIEW_MAX_TOKENS,
                task="阅读检测·题目审核",
            )
            invalid = parse_question_review(text, len(questions), expected)
        except (AIError, JsonParseError, InvalidQuizError) as exc:
            logger.warning("题目审核失败，保留原题：%s", exc)
            return questions
        if invalid:
            logger.info("题目审核剔除 %s 道：%s", len(invalid), invalid)
        return tuple(question for index, question in enumerate(questions) if index not in invalid)

    def _choice(self, items: Sequence[_T]) -> _T:
        """抽样统一走注入的 rng（测试可复现）；未注入时退回模块级 random。"""
        if self._rng is not None:
            return self._rng.choice(items)
        return random.choice(items)
