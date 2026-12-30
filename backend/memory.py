"""
Long-term candidate memory, derived with SQL from everything already stored:
interview_questions (scores, solved), problems (topics) and submissions (verdicts).

Nothing is written here. Memory is a *view* over the history, so it can never
drift out of sync with what actually happened, and there is no separate store to
update after each interview.
"""
import re
from collections import Counter

from sqlalchemy import func
from sqlalchemy.orm import Session

from models import Interview, InterviewQuestion, Problem, Submission

WEAK_BELOW = 60     # average topic score (0-100) below this = weak
STRONG_FROM = 75    # at or above this = strong
MAX_TOPICS = 3      # how many weak/strong topics to surface
MISTAKE_LABELS = {
    "wrong_answer": "Wrong answers (missed cases)",
    "time_limit_exceeded": "Too slow (time limit exceeded)",
    "memory_limit_exceeded": "Too much memory (memory limit exceeded)",
    "runtime_error": "Runtime errors",
    "compile_error": "Compile / syntax errors",
}
EXCEPTION_NAME = re.compile(r"\b([A-Z]\w*(?:Error|Exception))\b")


def topic_stats(db: Session, user_id: int, exclude_interview_id: int | None = None) -> list[dict]:
    """Average frozen question score per topic, across all of the user's interviews."""
    topic = func.unnest(Problem.topics).label("topic")
    q = (
        db.query(topic, func.avg(InterviewQuestion.score), func.count())
        .select_from(InterviewQuestion)
        .join(Interview, Interview.id == InterviewQuestion.interview_id)
        .join(Problem, Problem.id == InterviewQuestion.problem_id)
        .filter(Interview.user_id == user_id, InterviewQuestion.score.isnot(None))
    )
    if exclude_interview_id is not None:
        q = q.filter(Interview.id != exclude_interview_id)
    rows = q.group_by(topic).all()
    stats = [{"topic": t, "score": round(float(avg), 1), "questions": n} for t, avg, n in rows]
    return sorted(stats, key=lambda r: (r["score"], r["topic"]))


def solved_problem_ids(db: Session, user_id: int) -> list[int]:
    rows = (
        db.query(InterviewQuestion.problem_id)
        .join(Interview, Interview.id == InterviewQuestion.interview_id)
        .filter(Interview.user_id == user_id, InterviewQuestion.solved.is_(True))
        .distinct()
        .all()
    )
    return sorted(r[0] for r in rows)


def _exception_names(results: list[dict]) -> Counter:
    """Pulls 'IndexError'-style names out of the judge's per-test error messages."""
    names = Counter()
    for result in results:
        for test in result.get("tests", []):
            match = EXCEPTION_NAME.search(test.get("error") or "")
            if match:
                names[match.group(1)] += 1
                break  # one per submission: we're counting habits, not test cases
    return names


def mistakes(db: Session, user_id: int, exclude_interview_id: int | None = None, limit: int = 3) -> list[dict]:
    """The candidate's most frequent failing verdicts on Submit, most common first."""
    base = (
        db.query(Submission)
        .join(Interview, Interview.id == Submission.interview_id)
        .filter(Interview.user_id == user_id, Submission.kind == "submit", Submission.status.in_(MISTAKE_LABELS))
    )
    if exclude_interview_id is not None:
        base = base.filter(Interview.id != exclude_interview_id)

    counts = (
        base.with_entities(Submission.status, func.count())
        .group_by(Submission.status)
        .order_by(func.count().desc(), Submission.status)
        .limit(limit)
        .all()
    )
    out = []
    for status, n in counts:
        label = MISTAKE_LABELS[status]
        if status == "runtime_error":
            recent = base.filter(Submission.status == "runtime_error").order_by(Submission.id.desc()).limit(20)
            common = [name for name, _ in _exception_names([s.result for s in recent]).most_common(2)]
            if common:
                label += f" ({', '.join(common)})"
        out.append({"status": status, "label": label, "count": n})
    return out


def get_profile(db: Session, user_id: int, exclude_interview_id: int | None = None) -> dict:
    """
    Everything the system remembers about a candidate. `exclude_interview_id` keeps
    the interview that's starting right now out of its own "history".
    """
    interviews = db.query(func.count(Interview.id)).filter(Interview.user_id == user_id)
    if exclude_interview_id is not None:
        interviews = interviews.filter(Interview.id != exclude_interview_id)

    topics = topic_stats(db, user_id, exclude_interview_id)
    weak = [t["topic"] for t in topics if t["score"] < WEAK_BELOW][:MAX_TOPICS]
    strong = [t["topic"] for t in reversed(topics) if t["score"] >= STRONG_FROM][:MAX_TOPICS]
    hints = (
        db.query(func.avg(InterviewQuestion.hints_used))
        .join(Interview, Interview.id == InterviewQuestion.interview_id)
        .filter(Interview.user_id == user_id, InterviewQuestion.finished_at.isnot(None))
        .scalar()
    )
    return {
        "user_id": user_id,
        "interviews": interviews.scalar(),
        "topics": topics,
        "weak_topics": weak,
        "strong_topics": strong,
        "solved_problem_ids": solved_problem_ids(db, user_id),
        "mistakes": mistakes(db, user_id, exclude_interview_id),
        "avg_hints_per_question": round(float(hints), 2) if hints is not None else None,
    }


def for_state(profile: dict) -> dict | None:
    """The compact slice that goes into graph state (and so into prompts). None = new candidate."""
    if not profile["topics"] and not profile["mistakes"]:
        return None
    return {
        "interviews": profile["interviews"],
        "weak_topics": profile["weak_topics"],
        "strong_topics": profile["strong_topics"],
        "solved_problem_ids": profile["solved_problem_ids"],
        "mistakes": profile["mistakes"],
        "avg_hints_per_question": profile["avg_hints_per_question"],
    }
