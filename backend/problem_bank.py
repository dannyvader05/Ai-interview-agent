"""
Problem DB tool: every read/write of problems and asked questions goes through
these plain functions (graph nodes and routes both use them), so Phase 7 can wrap
them as MCP tools without touching callers.
"""
from sqlalchemy import func
from sqlalchemy.orm import Session

from executor import starter_code
from models import InterviewQuestion, Problem

DIFFICULTIES = ["easy", "medium", "hard"]


def pick_problem(db: Session, difficulty: str, topics: list[str], exclude_ids: list[int]) -> Problem | None:
    """
    Deterministic pick, no LLM: not asked yet, preferring (1) the requested difficulty,
    then the nearest other difficulty, and within one difficulty (2) an overlapping
    topic. Returns None only when every problem has been asked.
    """
    by_distance = sorted(DIFFICULTIES, key=lambda d: abs(DIFFICULTIES.index(d) - DIFFICULTIES.index(difficulty)))
    for level in by_distance:
        problem = _pick_at(db, level, topics, exclude_ids)
        if problem is not None:
            return problem
    return None


def _pick_at(db: Session, difficulty: str, topics: list[str], exclude_ids: list[int]) -> Problem | None:
    base = db.query(Problem).filter(Problem.difficulty == difficulty)
    if exclude_ids:
        base = base.filter(Problem.id.notin_(exclude_ids))
    # Prefer problems we can actually run (have a signature), then lowest id.
    order = (Problem.signature.is_(None), Problem.id)
    if topics:
        hit = base.filter(Problem.topics.overlap(topics)).order_by(*order).first()
        if hit:
            return hit
    return base.order_by(*order).first()  # fallback: ignore topics


def get_problem(db: Session, problem_id: int) -> Problem | None:
    return db.get(Problem, problem_id)


def record_question(db: Session, interview_id: int, problem_id: int) -> InterviewQuestion:
    position = (
        db.query(func.count(InterviewQuestion.id)).filter(InterviewQuestion.interview_id == interview_id).scalar() + 1
    )
    q = InterviewQuestion(interview_id=interview_id, problem_id=problem_id, position=position)
    db.add(q)
    db.commit()
    db.refresh(q)
    return q


def get_question(db: Session, interview_id: int, problem_id: int) -> InterviewQuestion | None:
    return (
        db.query(InterviewQuestion)
        .filter_by(interview_id=interview_id, problem_id=problem_id)
        .order_by(InterviewQuestion.id.desc())
        .first()
    )


def public_view(problem: Problem, with_starter: bool = True) -> dict:
    """
    What the candidate's browser may see. Excludes hidden tests, expected outputs
    of hidden tests, expected complexity, hints, and topics (topics like
    "dynamic_programming" would give the approach away).
    """
    view = {
        "id": problem.id,
        "title": problem.title,
        "description": problem.description,
        "difficulty": problem.difficulty,
        "constraints": problem.constraints,
        "examples": [{"input": t["input"], "output": t["output"]} for t in problem.test_cases if not t.get("hidden")],
        "executable": problem.signature is not None,
        "hints_available": len(problem.hints or []),  # the count only; text comes via /hint
    }
    if with_starter and problem.signature:
        view["starter_code"] = starter_code(problem.signature)
    return view
