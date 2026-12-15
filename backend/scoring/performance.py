"""
Performance Evaluator: turns the facts about one question (QuestionStats) into
component scores and a 0-100 score, then aggregates per topic and overall.

Everything here is a pure function of its inputs: no DB, no clock, no LLM. That
is what makes the scoring explainable and unit-testable.
"""
from dataclasses import asdict, dataclass

from . import config


@dataclass(frozen=True)
class QuestionStats:
    """Facts about one asked question, gathered by report.py with SQL."""
    difficulty: str
    solved: bool                       # some submit was accepted
    submits: int
    runs: int
    failed_submits_before_accept: int  # all failed submits if never solved
    slow_submits: int                  # time_limit_exceeded / memory_limit_exceeded
    best_submit_ratio: float           # max passed/total over submits (0 if none)
    best_run_ratio: float              # same over runs (sample tests)
    hints_used: int
    seconds_to_solve: float | None     # asked → first accepted submit
    seconds_spent: float               # asked → moved on (or now)

    def to_dict(self) -> dict:
        return asdict(self)


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def correctness(s: QuestionStats) -> float:
    if s.solved:
        return 1.0
    if s.submits:
        return config.UNSOLVED_SUBMIT_CREDIT * s.best_submit_ratio
    return config.UNSOLVED_RUN_CREDIT * s.best_run_ratio


def time_score(seconds: float, difficulty: str) -> float:
    """1.0 within the budget, then linear down to SLOWEST_TIME_SCORE at 2x the budget."""
    budget = config.TIME_BUDGET_MIN[difficulty] * 60
    if seconds <= budget:
        return 1.0
    overshoot = min(1.0, (seconds - budget) / budget)  # 0 at budget, 1 at 2x budget
    return 1.0 - overshoot * (1.0 - config.SLOWEST_TIME_SCORE)


def problem_solving(s: QuestionStats) -> float:
    if not s.solved:
        # No accepted solution: only the partial progress counts, at half value.
        return 0.5 * correctness(s)
    attempts = _clamp(1.0 - config.FAILED_SUBMIT_PENALTY * s.failed_submits_before_accept)
    return 0.5 * attempts + 0.5 * time_score(s.seconds_to_solve or 0.0, s.difficulty)


def complexity(s: QuestionStats) -> float:
    """
    Proxy, not proof: code that passes every test inside the sandbox's time and
    memory limits gets full marks; each TLE/MLE submit along the way costs some.
    Code that never passed can't be judged on efficiency, so it gets 0.
    """
    if not s.solved:
        return 0.0
    return max(config.MIN_COMPLEXITY_WHEN_SOLVED, 1.0 - config.SLOW_SUBMIT_PENALTY * s.slow_submits)


def hints(s: QuestionStats) -> float:
    return config.HINT_SCORES[min(s.hints_used, len(config.HINT_SCORES) - 1)]


COMPONENTS = {
    "correctness": correctness,
    "problem_solving": problem_solving,
    "complexity": complexity,
    "hints": hints,
}


def score_question(s: QuestionStats) -> dict:
    """
    Returns {"score": 0-100, "components": {name: 0-1}, "not_measured": [...]}.
    Weighted mean over the measured components, renormalised so they sum to 1.
    """
    components = {name: round(fn(s), 3) for name, fn in COMPONENTS.items()}
    total_weight = sum(config.WEIGHTS[name] for name in config.MEASURED)
    weighted = sum(config.WEIGHTS[name] * components[name] for name in config.MEASURED)
    return {
        "score": round(100 * weighted / total_weight, 1),
        "components": components,
        "not_measured": [k for k in config.WEIGHTS if k not in config.MEASURED],
    }


def overall_score(questions: list[dict]) -> float | None:
    """questions: [{"difficulty", "score"}]. Difficulty-weighted mean; None if no questions."""
    if not questions:
        return None
    weights = [config.DIFFICULTY_WEIGHT[q["difficulty"]] for q in questions]
    total = sum(w * q["score"] for w, q in zip(weights, questions, strict=True))
    return round(total / sum(weights), 1)


def topic_scores(questions: list[dict]) -> list[dict]:
    """
    questions: [{"topics", "score"}]. A question counts towards each of its topics.
    Returns [{"topic", "score", "questions"}] sorted strongest first.
    """
    by_topic: dict[str, list[float]] = {}
    for q in questions:
        for topic in q["topics"]:
            by_topic.setdefault(topic, []).append(q["score"])
    rows = [
        {"topic": t, "score": round(sum(v) / len(v), 1), "questions": len(v)}
        for t, v in by_topic.items()
    ]
    return sorted(rows, key=lambda r: (-r["score"], r["topic"]))
