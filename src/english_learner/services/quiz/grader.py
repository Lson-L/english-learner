"""阅读检测判分：AI 讲评、产出题解析、盲评与本地证据。

从 `ReadingQuizService` 拆出：只负责“把一次作答批改出来”，
不决定等级、不落库。等级后验在 `level_resolver.py`，落库仍在 service。
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from ...models.entities import (
    Article,
    EvidenceObservation,
    Profile,
    QuizProduction,
    ReadingQuiz,
    normalize_cefr_level,
)
from ..ai_client import AIError
from ..ai_protocol import TextCompleter
from ..json_utils import JsonParseError, parse_json_object
from ..level_estimator import observations_from_quiz
from ..prompts import (
    PROMPT_VERSION,
    QuizHistoryEntry,
    build_blind_level_messages,
    build_quiz_grading_messages,
)
from ..quiz_calibration import difficulty_stats, skill_stats
from .constants import BLIND_MAX_TOKENS, GRADING_MAX_TOKENS
from .models import EvidenceSummary
from .parsing import (
    _missing_production_scores,
    _parse_error_types,
    _parse_explanations,
    _parse_productions,
)
from .scoring import score_quiz_evidence

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GradedSubmission:
    """一次提交在“AI 讲评 + 本地解析”之后的中间结果。"""

    data: dict[str, object]
    practice_mode: bool
    blind_level: str
    productions: tuple[QuizProduction, ...]
    production_scores: tuple[int, ...]
    production_scored: tuple[bool, ...]
    unscored_count: int
    short_score: int
    explanations: tuple[str, ...]
    error_types: tuple[str, ...]
    evidence: EvidenceSummary
    stored_observations: tuple[EvidenceObservation, ...]


class QuizGrader:
    """讲评 + 盲评 + 本地证据；一个实例只在一次后台任务里使用。"""

    def __init__(self, client: TextCompleter) -> None:
        self._client = client

    def grade_submission(
        self,
        article: Article,
        quiz: ReadingQuiz,
        normalized: tuple[int, ...],
        choice_correct: int,
        *,
        profile: Profile,
        self_report: str,
        texts: list[str],
        notes: tuple[str, ...],
        practice_mode: bool,
        history: Sequence[QuizHistoryEntry],
        completed: Sequence[ReadingQuiz],
    ) -> GradedSubmission:
        """并行盲评 + 讲评，并把 AI 输出解析成结构化中间结果。"""
        # 盲评和讲评互不依赖：正式检测时并行调用，练习模式直接跳过盲评
        # （练习结果不写等级证据，盲评没有任何消费者）。
        blind_level = ""
        if practice_mode:
            data = self.grade_with_repair(
                profile,
                article,
                quiz,
                normalized,
                choice_correct,
                self_report=self_report,
                production_texts=texts,
                choice_notes=notes,
                history=history,
                completed=completed,
            )
        else:
            with ThreadPoolExecutor(max_workers=1) as pool:
                blind_future = pool.submit(
                    self.blind_level,
                    article,
                    quiz,
                    normalized,
                    choice_correct,
                    texts,
                    notes,
                )
                data = self.grade_with_repair(
                    profile,
                    article,
                    quiz,
                    normalized,
                    choice_correct,
                    self_report=self_report,
                    production_texts=texts,
                    choice_notes=notes,
                    history=history,
                    completed=completed,
                )
                try:
                    blind_level = blind_future.result()
                except Exception:  # noqa: BLE001 - 盲评失败不能影响讲评
                    logger.exception("盲评线程异常，本次不加入盲评信号")

        productions = _parse_productions(data, quiz, texts)
        production_scores = tuple(item.score for item in productions)
        production_scored = tuple(item.scored for item in productions)
        unscored_count = sum(1 for item in productions if not item.scored)
        short_score = production_scores[0] if production_scores else 0
        explanations = _parse_explanations(data, quiz)
        error_types = _parse_error_types(data, quiz, normalized)
        evidence = score_quiz_evidence(
            profile.cefr_level,
            quiz,
            normalized,
            production_scores=production_scores,
            production_scored=production_scored,
            self_report=self_report,
        )
        stored_observations = observations_from_quiz(
            quiz,
            normalized,
            production_scores,
            production_scored=production_scored,
        )
        return GradedSubmission(
            data=data,
            practice_mode=practice_mode,
            blind_level=blind_level,
            productions=productions,
            production_scores=production_scores,
            production_scored=production_scored,
            unscored_count=unscored_count,
            short_score=short_score,
            explanations=explanations,
            error_types=error_types,
            evidence=evidence,
            stored_observations=stored_observations,
        )

    def grade_with_repair(
        self,
        profile: Profile,
        article: Article,
        quiz: ReadingQuiz,
        answers: tuple[int, ...],
        choice_correct: int,
        *,
        self_report: str,
        production_texts: list[str],
        choice_notes: Sequence[str],
        history: Sequence[QuizHistoryEntry],
        completed: Sequence[ReadingQuiz],
    ) -> dict[str, object]:
        """讲评调用；JSON 或产出题分数缺失时带原因重试一次。

        第二次仍缺分数时不再阻塞用户：缺失的产出题会标记为“未评分”，
        不进入等级证据，避免把模型格式问题算成学生答错。
        """
        last_note = ""
        for attempt in range(2):
            messages = build_quiz_grading_messages(
                profile,
                article,
                quiz,
                answers,
                choice_correct,
                self_report=self_report,
                production_texts=production_texts,
                choice_notes=choice_notes,
                history=history,
                difficulty_stats=difficulty_stats(completed),
                skill_stats=skill_stats(completed),
                repair_note=last_note,
            )
            logger.info(
                "阅读检测讲评 prompt=%s article=%s choice=%s/%s level=%s attempt=%s",
                PROMPT_VERSION,
                article.title,
                choice_correct,
                quiz.choice_total,
                profile.cefr_level,
                attempt + 1,
            )
            text = self._client.complete_json(
                messages,
                temperature=0.2,
                max_tokens=GRADING_MAX_TOKENS,
                task="阅读检测·讲评",
            )
            try:
                data = parse_json_object(text)
            except JsonParseError as exc:
                if attempt == 0:
                    last_note = "输出不是合法 JSON；请只输出一个 JSON 对象，不要解释或代码围栏。"
                    logger.warning("阅读检测讲评 JSON 解析失败，按原因重试：%s", exc)
                    continue
                logger.warning("阅读检测讲评 JSON 解析失败：%s", exc)
                raise AIError(
                    "AI 讲评结果无法解析",
                    "模型没有按 JSON 格式返回，可以重试一次，题目会保留。",
                    retryable=True,
                    kind="format",
                ) from exc

            missing = _missing_production_scores(data, quiz, production_texts)
            if not missing:
                return data
            if attempt == 0:
                last_note = (
                    f"上一次输出缺少第 {', '.join(str(index + 1) for index in missing)} 道"
                    f"产出题的分数；production_scores 必须恰好 {quiz.short_total} 条，"
                    "每条为 0 或 1。"
                )
                logger.warning("讲评缺少产出题分数，按原因重试：%s", missing)
                continue
            logger.warning("讲评仍缺少产出题分数，标记为未评分：%s", missing)
            return data
        raise AIError(
            "AI 讲评失败",
            "请稍后重试，题目和作答都会保留。",
            retryable=True,
            kind="format",
        )

    def blind_level(
        self,
        article: Article,
        quiz: ReadingQuiz,
        answers: tuple[int, ...],
        choice_correct: int,
        production_texts: list[str],
        choice_notes: Sequence[str] = (),
    ) -> str:
        """盲评调用；失败时返回空串，不影响讲评与本地后验。"""
        messages = build_blind_level_messages(
            article, quiz, answers, choice_correct, production_texts, choice_notes
        )
        try:
            text = self._client.complete_json(
                messages,
                temperature=0.2,
                max_tokens=BLIND_MAX_TOKENS,
                task="阅读检测·盲评",
            )
            data = parse_json_object(text)
        except (AIError, JsonParseError) as exc:
            logger.warning("盲评失败，本次不加入盲评信号：%s", exc)
            return ""
        level = normalize_cefr_level(data.get("cefr"))
        if level:
            logger.info("盲评建议等级：%s", level)
        return level
