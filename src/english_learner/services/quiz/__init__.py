"""阅读检测：AI 输出解析、本地评分与编排服务。

分层：
- constants：阈值、额度与提示词常量；
- models：结果对象与异常；
- parsing：AI 输出解析与本地归一化；
- scoring：本地证据打分与等级策略；
- generator：两轮出题、题型抽样、题目审核与重试；
- grader：AI 讲评、盲评、产出题解析与本地证据；
- level_resolver：后验、连续证据策略与讲评文案；
- service：ReadingQuizService 编排与落库（保留同名门面方法）。
"""

from .models import EvidenceSummary, InvalidQuizError, LevelDecision, QuizOutcome
from .service import ReadingQuizService

__all__ = [
    "EvidenceSummary",
    "InvalidQuizError",
    "LevelDecision",
    "QuizOutcome",
    "ReadingQuizService",
]
