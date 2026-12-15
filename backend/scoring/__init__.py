"""
Phase 4 scoring: Performance Evaluator + Difficulty Manager. Pure Python, no LLM.

- config.py      every weight and threshold (change numbers here, not in the logic)
- performance.py pure functions: stats in, scores out (unit-testable without a DB)
- difficulty.py  pure function: picks the next problem's difficulty
- report.py      the only DB-aware part: SQL stats per question, finalize, report
"""
from .difficulty import next_difficulty
from .performance import QuestionStats, overall_score, score_question, topic_scores
from .report import finalize_question, interview_report

__all__ = [
    "QuestionStats",
    "finalize_question",
    "interview_report",
    "next_difficulty",
    "overall_score",
    "score_question",
    "topic_scores",
]
