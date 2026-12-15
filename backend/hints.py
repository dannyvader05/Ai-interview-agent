"""
Hint agent: progressive, pre-written hints, no LLM.

Each problem carries three hints in the seed data, from a nudge (level 1) to the
approach (level 2) to an outline of the algorithm (level 3). They are handed out
strictly in order, counted per asked question, and every hint lowers that
question's score (see scoring/config.py HINT_SCORES).
"""
from sqlalchemy.orm import Session

from models import InterviewQuestion, Problem


def next_hint(problem: Problem, question: InterviewQuestion) -> dict | None:
    """The hint the candidate would get next, or None when they are used up."""
    available = problem.hints or []
    level = question.hints_used + 1
    if level > len(available):
        return None
    return {"level": level, "total": len(available), "text": available[level - 1]}


def give_hint(db: Session, problem: Problem, question: InterviewQuestion) -> dict | None:
    """Hands out the next hint and records it. None when no hints are left."""
    hint = next_hint(problem, question)
    if hint is not None:
        question.hints_used = hint["level"]
        db.commit()
    return hint
