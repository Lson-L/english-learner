"""ReadingQuizService：阅读检测的编排层（出题 / 判分 / 调级 / 落库）。

具体职责已按层拆开：
- `generator.QuizGenerator`：两轮出题、题型抽样、审核与重试；
- `grader.QuizGrader`：AI 讲评、盲评、产出题解析与本地证据；
- `level_resolver.LevelResolver`：后验、连续证据策略与讲评文案；
- 本类只保留会话级编排与数据库写入，并保留同名门面方法，旧调用无需改动。
"""

from __future__ import annotations

import logging
import random
from collections.abc import Callable, Sequence

from ...models.entities import (
    Article,
    AssessmentResult,
    LevelEvidence,
    Profile,
    QuizQuestion,
    ReadingQuiz,
    RealText,
    normalize_cefr_level,
    now_iso,
)
from ...storage.db import DuplicateError
from ...storage.repositories import (
    LevelEvidenceRepo,
    ProfileRepo,
    QuizRepo,
    RealTextRepo,
    ReviewRepo,
)
from ..ai_client import AIError
from ..ai_protocol import TextCompleter
from ..learner_memory import LearnerMemory
from ..level_estimator import posterior_to_tuple
from ..prompts import QuizQuestionType
from ..real_text_feedback import record_completion as record_real_text_completion
from .generator import QuizGenerator
from .grader import GradedSubmission, QuizGrader
from .level_resolver import LevelResolution, LevelResolver
from .models import QuizOutcome
from .parsing import _normalize_answers, _normalize_choice_notes, _normalize_production_texts
from .scoring import choose_boundary_level, history_entries

logger = logging.getLogger(__name__)


class ReadingQuizService:
    """出题 + 判分 + 讲评 + 调级。一个实例只在一次后台任务里使用。"""

    def __init__(
        self,
        client: TextCompleter,
        quiz_repo: QuizRepo,
        profile_repo: ProfileRepo,
        evidence_repo: LevelEvidenceRepo | None = None,
        review_repo: ReviewRepo | None = None,
        *,
        shuffle_options: bool = True,
        rng: random.Random | None = None,
        memory_provider: Callable[[], LearnerMemory] | None = None,
        real_text_repo: RealTextRepo | None = None,
    ) -> None:
        self._quizzes = quiz_repo
        self._profiles = profile_repo
        self._evidence = evidence_repo
        # M7.1 / M7.2：真实文章练习完成时回写供给历史（失败不阻断结果落库）。
        self._real_texts = real_text_repo
        self._generator = QuizGenerator(
            client,
            quiz_repo,
            shuffle_options=shuffle_options,
            rng=rng,
            memory_provider=memory_provider,
        )
        self._grader = QuizGrader(client)
        self._resolver = LevelResolver(evidence_repo, review_repo)

    # ------------------------------------------------------------ 出题 / 缓存
    def get_cached(self, article_id: int) -> ReadingQuiz | None:
        """读取已缓存的题目（不论是否已作答），不调用 AI。"""
        return self._quizzes.get_by_article(article_id)

    def save_self_report(self, quiz_id: int | None, self_report: str) -> None:
        """首次检测开场先记录阅读自评（还没作答也能保存，重开检测不丢）。

        `submit` 落库时会用第二轮页面上最终确认的值再写一次。
        """
        if quiz_id is None:
            return
        report = (self_report or "").strip()
        if not report:
            return
        self._quizzes.save_self_report(int(quiz_id), report)

    def is_practice_day(self, article: Article, quiz_id: int | None = None) -> bool:
        """今天是否已经完成过一次正式检测（本次只能练手）。

        真实文章（M7.1）恒为练习模式：难度是预估的，不能写等级证据。
        正式检测仍以证据表为准；没有注入证据仓库时退回按完成日期统计。
        """
        if (article.source or "") == "real":
            return True
        if self._evidence is not None:
            return self._evidence.count_on(article.article_date, exclude_quiz_id=quiz_id) > 0
        return self._quizzes.count_completed_on(article.article_date, exclude_id=quiz_id) > 0

    def seed_bundled_quiz(self, article: Article, text: RealText) -> ReadingQuiz:
        """把真实文章自带的 4 道预置题落库（M7.1，0 次 AI）。

        - 同一篇文章已有题目（含用户先手动出题的情况）直接返回，避免重复插入；
        - `stage=2`：界面不会触发第二轮出题，也不会等 AI 讲评；
        - `practice_mode=True`：提交时走本地判分、不调等级。
        """
        if article.id is None:
            raise AIError("文章还没有保存", "请先让今天的文章生成完成，再做阅读检测。")
        cached = self._quizzes.get_by_article(article.id)
        if cached is not None:
            return cached
        questions = tuple(text.questions)
        if not questions:
            raise AIError("这篇真实文章没有预置题目", "可以换一篇，或让 AI 生成一篇文章。")
        quiz = ReadingQuiz(
            article_id=article.id,
            article_date=article.article_date,
            level=normalize_cefr_level(article.level, text.level),
            questions=questions,
            explanations=tuple(question.explanation for question in questions),
            practice_mode=True,
            stage=2,
            created_at=now_iso(),
        )
        try:
            stored = self._quizzes.insert(quiz)
        except DuplicateError:
            existing = self._quizzes.get_by_article(article.id)
            if existing is None:
                raise
            stored = existing
        logger.info(
            "真实文章预置题目已入库：article=%s 题目数=%s", article.id, len(stored.questions)
        )
        return stored

    def get_or_create(self, article: Article, level: str) -> ReadingQuiz:
        """当天文章已有题目就直接返回；否则生成第一轮题目并落库。"""
        if article.id is None:
            raise AIError("文章还没有保存", "请先让今日文章生成完成，再做阅读检测。")

        cached = self._quizzes.get_by_article(article.id)
        if cached is not None:
            logger.info("命中阅读检测缓存：article=%s stage=%s", article.id, cached.stage)
            return cached

        questions = self.generate_stage_one(article, level)
        quiz = ReadingQuiz(
            article_id=article.id,
            article_date=article.article_date,
            level=normalize_cefr_level(level, article.level),
            questions=questions,
            stage=1,
            created_at=now_iso(),
        )
        try:
            stored = self._quizzes.insert(quiz)
        except DuplicateError:
            existing = self._quizzes.get_by_article(article.id)
            if existing is None:
                raise
            stored = existing
        logger.info("阅读检测第一轮已入库：article=%s 题目数=%s", article.id, len(stored.questions))
        return stored

    # ------------------------------------------------------------ 出题门面
    def generate_stage_one(self, article: Article, level: str) -> tuple[QuizQuestion, ...]:
        """生成第一轮题目；门面保留在 service，旧调用与测试无需感知拆分。"""
        return self._generator.generate_stage_one(article, level)

    def generate_stage_two(
        self,
        article: Article,
        level: str,
        target_level: str,
        *,
        previous: Sequence[QuizQuestion] = (),
    ) -> tuple[QuizQuestion, ...]:
        """生成第二轮题目；门面保留在 service。"""
        return self._generator.generate_stage_two(
            article,
            level,
            target_level,
            previous=previous,
        )

    def _pick_stage_one_types(self) -> tuple[QuizQuestionType, ...]:
        """兼容门面：出题多样性单测仍从 service 访问。"""
        return self._generator.pick_stage_one_types()

    def _pick_boundary_types(self, count: int) -> tuple[QuizQuestionType, ...]:
        """兼容门面：出题多样性单测仍从 service 访问。"""
        return self._generator.pick_boundary_types(count)

    def _avoid_stems(self, article_id: int | None) -> tuple[str, ...]:
        """兼容门面：题干避让单测仍从 service 访问。"""
        return self._generator.avoid_stems(article_id)

    def _weak_skills(self) -> tuple[str, ...]:
        """兼容门面：薄弱技能单测仍从 service 访问。"""
        return self._generator.weak_skills()

    # ------------------------------------------------------------ 作答推进
    def advance_stage(
        self,
        article: Article,
        quiz: ReadingQuiz,
        answers: tuple[int, ...],
        *,
        choice_notes: Sequence[str] = (),
    ) -> ReadingQuiz:
        """写入第一轮作答，按正确率生成第二轮并追加到同一套题。

        `choice_notes` 与选择题一一对应，只有选了「不知道」的题会保留说明。
        """
        if quiz.id is None:
            raise AIError("题目还没有保存", "请先重新打开阅读检测。")
        if quiz.completed:
            return quiz
        if quiz.stage >= 2:
            return quiz

        normalized = _normalize_answers(answers, quiz)
        if any(index == -1 for index in normalized):
            raise AIError("还有选择题没有作答", "请把第一轮的每道选择题都选完。")
        notes = _normalize_choice_notes(choice_notes, quiz, normalized)

        correct = sum(
            1
            for question, chosen in zip(quiz.choice_questions, normalized, strict=False)
            if chosen == question.answer_index
        )
        target = choose_boundary_level(quiz.level, correct, quiz.choice_total)
        logger.info(
            "第一轮 %s/%s，边界等级 %s → %s",
            correct,
            quiz.choice_total,
            quiz.level,
            target,
        )

        # 先保存第一轮答案，再请求第二轮：出题失败/关窗后重进仍能回显已选项。
        self._quizzes.save_stage_answers(quiz.id, normalized, notes)
        questions = self.generate_stage_two(
            article,
            quiz.level,
            target,
            previous=quiz.choice_questions,
        )
        stored = self._quizzes.append_questions(quiz.id, questions, stage=2)
        logger.info("第二轮已追加：quiz=%s 总题数=%s", quiz.id, len(stored.questions))
        return stored

    # ------------------------------------------------------------ 判分 / 调级
    def submit(
        self,
        article: Article,
        quiz: ReadingQuiz,
        answers: tuple[int, ...],
        profile: Profile,
        *,
        short_answer_text: str = "",
        self_report: str = "ok",
        production_texts: tuple[str, ...] | list[str] | None = None,
        choice_notes: Sequence[str] = (),
    ) -> QuizOutcome:
        """本地判分 → 盲评 + AI 讲评 → 本地后验 → 保存画像与结果。

        AI 失败时不会修改画像；题目缓存保留，用户可以直接重试。
        """
        if quiz.id is None:
            raise AIError("题目还没有保存", "请先重新打开阅读检测。")
        if quiz.completed:
            raise AIError("今天的阅读检测已经完成了", "可以直接查看结果，明天读新文章再做。")
        if quiz.stage < 2:
            raise AIError("请先完成第一轮题目", "第一轮提交后才会生成边界题。")

        normalized = _normalize_answers(answers, quiz)
        if any(index == -1 for index in normalized):
            raise AIError("还有选择题没有作答", "请把每道选择题都选完再提交。")
        notes = _normalize_choice_notes(choice_notes, quiz, normalized)
        texts = _normalize_production_texts(quiz, production_texts, short_answer_text)
        choice_correct = sum(
            1
            for question, chosen in zip(quiz.choice_questions, normalized, strict=False)
            if chosen == question.answer_index
        )

        # M7.1：真实文章固定练习模式——本地判分、逐题讲评用预置解析，
        # 不调用 AI、不写等级证据、不改画像。
        if (article.source or "") == "real":
            return self._submit_real_practice(
                article,
                quiz,
                normalized,
                notes,
                profile,
                self_report,
                choice_correct,
            )

        # 练习模式的历史只用于展示，不进入讲评历史/难度统计，避免影响后续判断。
        recent = [
            (item_quiz, title)
            for item_quiz, title in self._quizzes.list_recent_completed_with_titles(limit=8)
            if not item_quiz.practice_mode
        ]
        history = history_entries(recent)
        completed = [item[0] for item in recent]
        practice_mode = self.is_practice_day(article, quiz.id)

        graded = self._grader.grade_submission(
            article,
            quiz,
            normalized,
            choice_correct,
            profile=profile,
            self_report=self_report,
            texts=texts,
            notes=notes,
            practice_mode=practice_mode,
            history=history,
            completed=completed,
        )
        resolution = self._resolver.resolve(
            profile,
            quiz,
            graded,
            choice_correct,
            self_report=self_report,
        )
        stored_profile, stored_quiz = self._persist_submission(
            article,
            quiz,
            profile,
            normalized,
            notes,
            texts,
            graded,
            resolution,
            choice_correct,
            self_report=self_report,
        )

        logger.info(
            "阅读检测完成：选择 %s/%s，产出 %s/%s，总分 %s/%s，等级 %s → %s"
            "（后验 %s %.2f，建议 %s，待定 %s/%s，练习=%s）",
            choice_correct,
            quiz.choice_total,
            sum(graded.production_scores),
            quiz.short_total,
            resolution.score,
            quiz.total,
            profile.cefr_level,
            stored_profile.cefr_level,
            resolution.posterior.map_level,
            resolution.posterior.confidence,
            resolution.recommended,
            resolution.decision.pending_level or "-",
            resolution.decision.pending_count,
            graded.practice_mode,
        )
        return QuizOutcome(
            quiz=stored_quiz,
            profile=stored_profile,
            result=resolution.result,
            previous_level=profile.cefr_level,
            recommended_level=resolution.recommended,
            pending_level=resolution.decision.pending_level,
            pending_count=resolution.decision.pending_count,
            evidence=graded.evidence,
            posterior=resolution.posterior,
            confidence=resolution.posterior.confidence,
            practice_mode=graded.practice_mode,
            blind_level=graded.blind_level,
        )

    def _persist_submission(
        self,
        article: Article,
        quiz: ReadingQuiz,
        profile: Profile,
        normalized: tuple[int, ...],
        notes: tuple[str, ...],
        texts: list[str],
        graded: GradedSubmission,
        resolution: LevelResolution,
        choice_correct: int,
        *,
        self_report: str,
    ) -> tuple[Profile, ReadingQuiz]:
        """落库：画像（练习模式不写）、检测结果与等级证据。"""
        if graded.practice_mode:
            # 练习模式完全不写画像：等级、置信度、待定状态都保持原样。
            stored_profile = profile
        else:
            stored_profile = self._profiles.save(
                Profile(
                    cefr_level=resolution.result.cefr,
                    vocab_estimate=resolution.result.vocab_estimate,
                    strengths=resolution.result.strengths,
                    weaknesses=resolution.result.weaknesses,
                    comment=resolution.result.comment,
                    assessed_at=resolution.timestamp,
                    updated_at=resolution.timestamp,
                    pending_level=resolution.decision.pending_level,
                    pending_count=resolution.decision.pending_count,
                    level_confidence=resolution.posterior.confidence,
                    level_updated_reason=resolution.reason,
                )
            )
        stored_quiz = self._quizzes.save_result(
            quiz.id,
            answers=normalized,
            choice_notes=notes,
            explanations=graded.explanations,
            error_types=graded.error_types,
            short_answer_text=texts[0] if texts else "",
            short_answer_score=graded.short_score,
            self_report=self_report,
            score=resolution.score,
            recommended_level=resolution.recommended,
            previous_level=profile.cefr_level,
            result_level=stored_profile.cefr_level,
            pending_level=resolution.decision.pending_level,
            pending_count=resolution.decision.pending_count,
            feedback=resolution.result.comment,
            evidence_ratio=graded.evidence.ratio,
            productions=graded.productions,
            level_confidence=resolution.posterior.confidence,
            posterior=posterior_to_tuple(resolution.posterior),
            practice_mode=graded.practice_mode,
            completed_at=resolution.timestamp,
        )

        # 练习模式不写等级证据：它只用于当场练手，不能影响下一次正式检测的后验。
        if self._evidence is not None and not graded.practice_mode:
            self._evidence.insert(
                LevelEvidence(
                    source="quiz",
                    observed_at=resolution.timestamp,
                    evidence_date=article.article_date,
                    article_level=quiz.level,
                    quiz_id=quiz.id,
                    choice_correct=choice_correct,
                    choice_total=quiz.choice_total,
                    short_score=sum(graded.production_scores),
                    short_total=quiz.scored_production_total,
                    weighted_points=graded.evidence.points,
                    evidence_ratio=graded.evidence.ratio,
                    error_types=graded.error_types,
                    observations=graded.stored_observations,
                    posterior=posterior_to_tuple(resolution.posterior),
                    confidence=resolution.posterior.confidence,
                )
            )
        return stored_profile, stored_quiz

    def _submit_real_practice(
        self,
        article: Article,
        quiz: ReadingQuiz,
        normalized: tuple[int, ...],
        notes: tuple[str, ...],
        profile: Profile,
        self_report: str,
        choice_correct: int,
    ) -> QuizOutcome:
        """真实文章练习：0 次 AI 的本地判分 + 供给反馈回写（M7.1 / M7.2）。"""
        if quiz.id is None:
            raise AIError("题目还没有保存", "请先重新打开阅读检测。")
        questions = quiz.choice_questions
        explanations = tuple(
            quiz.explanations[index]
            if index < len(quiz.explanations) and quiz.explanations[index]
            else question.explanation
            for index, question in enumerate(questions)
        )
        total = len(questions)
        score = int(choice_correct)
        feedback = "真实文章练习：本地判分，不调整等级"
        timestamp = now_iso()

        stored = self._quizzes.save_result(
            quiz.id,
            answers=normalized,
            choice_notes=notes,
            explanations=explanations,
            score=score,
            previous_level=profile.cefr_level,
            result_level=profile.cefr_level,
            feedback=feedback,
            self_report=self_report,
            recommended_level=profile.cefr_level,
            pending_level=profile.pending_level,
            pending_count=profile.pending_count,
            practice_mode=True,
            completed_at=timestamp,
        )

        # 完成反馈驱动下一篇的间隔与难度；失败只记日志，不能把答题结果搞丢。
        if self._real_texts is not None and article.source_ref:
            ratio = score / total if total else 0.0
            try:
                record_real_text_completion(
                    self._real_texts,
                    article.source_ref,
                    score=ratio,
                    self_report=self_report,
                    completed_at=timestamp,
                )
            except Exception:  # noqa: BLE001 - 反馈是增强信息
                logger.warning("回写真实文章完成反馈失败：%s", article.source_ref, exc_info=True)

        result = AssessmentResult(
            cefr=profile.cefr_level,
            vocab_estimate=profile.vocab_estimate,
            strengths=profile.strengths,
            weaknesses=profile.weaknesses,
            comment=feedback,
        )
        logger.info(
            "真实文章练习完成：article=%s 选择 %s/%s，自评=%s",
            article.id,
            score,
            total,
            self_report,
        )
        return QuizOutcome(
            quiz=stored,
            profile=profile,
            result=result,
            previous_level=profile.cefr_level,
            recommended_level=profile.cefr_level,
            pending_level=profile.pending_level,
            pending_count=profile.pending_count,
            practice_mode=True,
        )
