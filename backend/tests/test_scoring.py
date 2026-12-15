"""
Phase 4: Hint agent, Performance Evaluator, Difficulty Manager.
The scoring functions are pure, so most tests need neither Docker nor a DB.
The last test checks the SQL stats against Postgres (skipped if it's not running).
"""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from hints import next_hint
from scoring import QuestionStats, config, next_difficulty, overall_score, score_question, topic_scores
from scoring.performance import time_score

PERFECT = QuestionStats(
    difficulty="easy", solved=True, submits=1, runs=1, failed_submits_before_accept=0,
    slow_submits=0, best_submit_ratio=1.0, best_run_ratio=1.0, hints_used=0,
    seconds_to_solve=300, seconds_spent=400,
)
UNTOUCHED = QuestionStats(
    difficulty="easy", solved=False, submits=0, runs=0, failed_submits_before_accept=0,
    slow_submits=0, best_submit_ratio=0.0, best_run_ratio=0.0, hints_used=0,
    seconds_to_solve=None, seconds_spent=60,
)


# --- Performance Evaluator ---

def test_perfect_question_scores_100():
    result = score_question(PERFECT)
    assert result["score"] == 100.0
    assert set(result["components"].values()) == {1.0}
    assert result["not_measured"] == ["code_quality", "communication"]


def test_untouched_question_keeps_only_hint_credit():
    # Nothing attempted: only the "no hints used" component is non-zero (5 / 75 of the weight).
    assert score_question(UNTOUCHED)["score"] == round(100 * 0.05 / 0.75, 1)


def test_each_hint_lowers_the_score():
    scores = [score_question(replace(PERFECT, hints_used=n))["score"] for n in range(4)]
    assert scores == sorted(scores, reverse=True) and len(set(scores)) == 4


def test_failed_submits_before_accept_cost_problem_solving():
    one_miss = score_question(replace(PERFECT, submits=2, failed_submits_before_accept=1))
    assert one_miss["components"]["problem_solving"] == pytest.approx(0.9)
    assert one_miss["score"] < 100


def test_tle_submits_lower_complexity_with_a_floor():
    assert score_question(replace(PERFECT, slow_submits=1))["components"]["complexity"] == 0.7
    assert score_question(replace(PERFECT, slow_submits=9))["components"]["complexity"] == config.MIN_COMPLEXITY_WHEN_SOLVED


def test_unsolved_gets_partial_credit_from_best_submit():
    partial = replace(UNTOUCHED, submits=2, failed_submits_before_accept=2, best_submit_ratio=0.8)
    c = score_question(partial)["components"]
    assert c["correctness"] == pytest.approx(0.56)
    assert c["complexity"] == 0.0


def test_runs_only_count_a_little():
    ran = replace(UNTOUCHED, runs=3, best_run_ratio=1.0)
    assert score_question(ran)["components"]["correctness"] == config.UNSOLVED_RUN_CREDIT


def test_time_score_curve():
    budget = config.TIME_BUDGET_MIN["easy"] * 60
    assert time_score(budget, "easy") == 1.0
    assert time_score(1.5 * budget, "easy") == pytest.approx(0.65)
    assert time_score(10 * budget, "easy") == pytest.approx(config.SLOWEST_TIME_SCORE)


def test_overall_is_difficulty_weighted():
    qs = [{"difficulty": "easy", "score": 100}, {"difficulty": "hard", "score": 40}]
    assert overall_score(qs) == 60.0  # (1*100 + 2*40) / 3
    assert overall_score([]) is None


def test_topic_scores_average_and_sort():
    qs = [
        {"topics": ["arrays", "hashing"], "score": 90},
        {"topics": ["arrays", "sorting"], "score": 50},
    ]
    assert topic_scores(qs) == [
        {"topic": "hashing", "score": 90.0, "questions": 1},
        {"topic": "arrays", "score": 70.0, "questions": 2},
        {"topic": "sorting", "score": 50.0, "questions": 1},
    ]


# --- Difficulty Manager ---

@pytest.mark.parametrize(
    ("current", "score", "hints", "expected"),
    [
        ("easy", 90, 0, "medium"),
        ("medium", 75, 0, "hard"),
        ("hard", 95, 0, "hard"),      # already at the top
        ("medium", 60, 0, "medium"),  # middle band: stay
        ("medium", 44.9, 0, "easy"),
        ("easy", 10, 0, "easy"),      # already at the bottom
        ("easy", 90, 3, "easy"),      # needed every hint: no step up
    ],
)
def test_next_difficulty(current, score, hints, expected):
    new, reason = next_difficulty(current, score, hints)
    assert new == expected and reason


# --- Hint agent ---

def test_hints_come_in_order_then_run_out():
    problem = SimpleNamespace(hints=["nudge", "approach", "outline"])
    question = SimpleNamespace(hints_used=0)
    seen = []
    while (hint := next_hint(problem, question)) is not None:
        seen.append((hint["level"], hint["text"]))
        question.hints_used = hint["level"]
    assert seen == [(1, "nudge"), (2, "approach"), (3, "outline")]


def test_problem_without_hints():
    assert next_hint(SimpleNamespace(hints=None), SimpleNamespace(hints_used=0)) is None


# --- SQL stats (needs Postgres) ---

def test_question_stats_from_sql():
    from sqlalchemy.exc import OperationalError

    from database import SessionLocal
    from models import Interview, InterviewQuestion, Problem, Submission
    from scoring.report import question_stats

    db = SessionLocal()
    try:
        problem = db.query(Problem).filter_by(title="Binary Search").one()
    except OperationalError:
        pytest.skip("Postgres is not running")

    interview = Interview(user_id=1, language="python", difficulty="easy", duration=30, topics=[])
    db.add(interview)
    db.commit()
    try:
        t0 = datetime.now(UTC) - timedelta(minutes=20)
        q = InterviewQuestion(interview_id=interview.id, problem_id=problem.id, position=1, asked_at=t0, hints_used=1)
        db.add(q)
        db.commit()

        def sub(kind, status, passed, minutes):
            return Submission(
                interview_id=interview.id, problem_id=problem.id, interview_question_id=q.id,
                kind=kind, language="python", code="x", status=status, passed=passed, total=5,
                result={}, created_at=t0 + timedelta(minutes=minutes),
            )

        db.add_all([
            sub("run", "wrong_answer", 1, 2),
            sub("submit", "wrong_answer", 3, 4),
            sub("submit", "time_limit_exceeded", 4, 6),
            sub("submit", "accepted", 5, 10),
            sub("submit", "wrong_answer", 2, 12),  # after the accept: not "before accept"
        ])
        db.commit()

        s = question_stats(db, q, "easy", until=t0 + timedelta(minutes=15))
        assert (s.submits, s.runs, s.slow_submits) == (4, 1, 1)
        assert s.solved and s.seconds_to_solve == 600
        assert s.failed_submits_before_accept == 2
        assert (s.best_submit_ratio, s.best_run_ratio) == (1.0, 0.2)
        assert s.hints_used == 1 and s.seconds_spent == 900
    finally:
        db.delete(interview)  # ON DELETE CASCADE removes the question and submissions
        db.commit()
        db.close()
