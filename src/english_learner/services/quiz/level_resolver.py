"""阅读检测等级判定：本地后验 + 连续证据策略 + 讲评文案。

从 `ReadingQuizService` 拆出：输入一次判分结果，输出建议等级、实际生效
等级与讲评结果；不负责落库（落库仍在 service），便于单独测试后验策略。
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from ...models.entities import AssessmentResult, Profile, ReadingQuiz, now_iso
from ...storage.repositories import LevelEvidenceRepo, ReviewRepo
from ..assessment_service import assessment_result_from_data
from ..level_estimator import (
    LevelPosterior,
    estimate_level,
    observations_from_blind_level,
    observations_from_self_report,
    replay_evidence,
    review_band_observations,
)
from .constants import BLIND_OBSERVATION_WEIGHT
from .grader import GradedSubmission
from .models import LevelDecision
from .scoring import _level_comment, _level_reason, apply_level_policy


@dataclass(frozen=True)
class LevelResolution:
    """本地后验 + 等级策略的结果，以及据此生成的讲评文案。"""

    posterior: LevelPosterior
    decision: LevelDecision
    recommended: str
    result: AssessmentResult
    score: int
    timestamp: str
    reason: str


class LevelResolver:
    """把本次证据、盲评、自评与历史回放合成后验，并决定等级。"""

    def __init__(
        self,
        evidence_repo: LevelEvidenceRepo | None = None,
        review_repo: ReviewRepo | None = None,
    ) -> None:
        self._evidence = evidence_repo
        self._reviews = review_repo

    def resolve(
        self,
        profile: Profile,
        quiz: ReadingQuiz,
        graded: GradedSubmission,
        choice_correct: int,
        *,
        self_report: str,
    ) -> LevelResolution:
        current_observations = list(graded.stored_observations)
        current_observations += list(
            observations_from_blind_level(
                graded.blind_level,
                current_level=profile.cefr_level,
                weight=BLIND_OBSERVATION_WEIGHT,
            )
        )
        current_observations += list(observations_from_self_report(self_report, profile.cefr_level))
        observations = list(current_observations)
        if self._evidence is not None:
            observations += list(replay_evidence(self._evidence.list_recent(limit=5)))
        if self._reviews is not None:
            observations += list(review_band_observations(self._reviews.list_band_stats()))
        posterior = estimate_level(profile.cefr_level, observations)

        if graded.practice_mode:
            recommended = profile.cefr_level
            decision = LevelDecision(
                profile.cefr_level,
                profile.pending_level,
                profile.pending_count,
                False,
                bool(profile.pending_level),
            )
        else:
            recommended = posterior.recommended_level
            decision = apply_level_policy(
                profile.cefr_level,
                recommended,
                profile.pending_level,
                profile.pending_count,
            )

        result = assessment_result_from_data(graded.data, profile.cefr_level)
        result = replace(result, cefr=decision.applied_level)
        result = self.merge_profile_details(profile, result)
        score = choice_correct + sum(graded.production_scores)
        if not result.comment:
            result = replace(
                result,
                comment=_level_comment(
                    profile.cefr_level,
                    decision,
                    recommended,
                    score,
                    quiz.total,
                    confidence=posterior.confidence,
                    practice_mode=graded.practice_mode,
                    unscored=graded.unscored_count,
                ),
            )

        timestamp = now_iso()
        reason = _level_reason(decision, posterior, practice_mode=graded.practice_mode)
        return LevelResolution(
            posterior=posterior,
            decision=decision,
            recommended=recommended,
            result=result,
            score=score,
            timestamp=timestamp,
            reason=reason,
        )

    @staticmethod
    def merge_profile_details(profile: Profile, result: AssessmentResult) -> AssessmentResult:
        """AI 少给字段时保留旧画像，别让一次答题把词汇量/优势清空。"""
        return AssessmentResult(
            cefr=result.cefr,
            vocab_estimate=result.vocab_estimate or profile.vocab_estimate,
            strengths=result.strengths or profile.strengths,
            weaknesses=result.weaknesses or profile.weaknesses,
            comment=result.comment,
        )
