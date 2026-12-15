"""
The DB-aware half of the Performance Evaluator.

Raw facts come from SQL aggregates over the submissions table (counts, best
ratios, first accepted time); performance.py then turns them into scores.
"""
from datetime import UTC, datetime

from sqlalchemy import Float, cast, func
from sqlalchemy.orm import Session

from models import Interview, InterviewQuestion, Problem, Submission

from .performance import QuestionStats, overall_score, score_question, topic_scores

SLOW = ("time_limit_exceeded", "memory_limit_exceeded")


def _now() -> datetime:
    return datetime.now(UTC)


def question_stats(db: Session, q: InterviewQuestion, difficulty: str, until: datetime) -> QuestionStats:
    """One aggregate query over this question's submissions (FILTER clauses split run/submit)."""
    S = Submission
    is_submit = S.kind == "submit"
    ratio = cast(S.passed, Float) / func.nullif(S.total, 0)

    row = (
        db.query(
            func.count().filter(is_submit).label("submits"),
            func.count().filter(S.kind == "run").label("runs"),
            func.count().filter(is_submit, S.status.in_(SLOW)).label("slow"),
            func.max(ratio).filter(is_submit).label("best_submit"),
            func.max(ratio).filter(S.kind == "run").label("best_run"),
            func.min(S.created_at).filter(is_submit, S.status == "accepted").label("accepted_at"),
        )
        .filter(S.interview_question_id == q.id)
        .one()
    )

    # Failed submits before the first accepted one (or all failed submits if never solved).
    failed = db.query(func.count()).filter(
        S.interview_question_id == q.id, is_submit, S.status != "accepted"
    )
    if row.accepted_at is not None:
        failed = failed.filter(S.created_at < row.accepted_at)

    solved_at = row.accepted_at
    return QuestionStats(
        difficulty=difficulty,
        solved=solved_at is not None,
        submits=row.submits,
        runs=row.runs,
        failed_submits_before_accept=failed.scalar(),
        slow_submits=row.slow,
        best_submit_ratio=round(row.best_submit or 0.0, 3),
        best_run_ratio=round(row.best_run or 0.0, 3),
        hints_used=q.hints_used,
        seconds_to_solve=(solved_at - q.asked_at).total_seconds() if solved_at else None,
        seconds_spent=max(0.0, (until - q.asked_at).total_seconds()),
    )


def evaluate_question(db: Session, q: InterviewQuestion, problem: Problem, until: datetime | None = None) -> dict:
    stats = question_stats(db, q, problem.difficulty, until or _now())
    return {**score_question(stats), "stats": stats.to_dict()}


def finalize_question(db: Session, q: InterviewQuestion) -> dict:
    """
    Freezes a question's score when the candidate moves on or the interview ends.
    Idempotent: a question that is already finished keeps its stored score.
    """
    if q.finished_at is None:
        q.finished_at = _now()
        q.score_breakdown = evaluate_question(db, q, db.get(Problem, q.problem_id), q.finished_at)
        q.score = q.score_breakdown["score"]
        db.commit()
    return q.score_breakdown


def interview_report(db: Session, interview: Interview) -> dict:
    """Per-question scores, per-topic scores and the overall score for one interview."""
    rows = (
        db.query(InterviewQuestion, Problem)
        .join(Problem, Problem.id == InterviewQuestion.problem_id)
        .filter(InterviewQuestion.interview_id == interview.id)
        .order_by(InterviewQuestion.position)
        .all()
    )

    questions = []
    for q, problem in rows:
        # Finished questions use the frozen score; the current one is scored live.
        result = q.score_breakdown or evaluate_question(db, q, problem)
        questions.append({
            "position": q.position,
            "problem_id": problem.id,
            "title": problem.title,
            "difficulty": problem.difficulty,
            "topics": problem.topics,
            "finished": q.finished_at is not None,
            **result,
        })

    topics = topic_scores(questions)
    return {
        "interview_id": interview.id,
        "status": interview.status,
        "overall_score": overall_score(questions),
        "questions": questions,
        "topics": topics,
        "strongest_topic": topics[0]["topic"] if topics else None,
        "weakest_topic": topics[-1]["topic"] if len(topics) > 1 else None,
        "difficulty_path": [q["difficulty"] for q in questions],
    }
