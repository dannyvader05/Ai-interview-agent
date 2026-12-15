"""
All Phase 4 scoring knobs in one place.

Weights follow the spec: correctness 40, problem solving 20, code quality 15,
complexity 10, communication 10, hints 5. Code quality and communication need
judgement (an LLM rubric), and Phase 4 is deliberately LLM-free, so they are
listed but not measured yet: a question's score is normalised over the
components we *can* measure deterministically (MEASURED).
"""

WEIGHTS = {
    "correctness": 0.40,
    "problem_solving": 0.20,
    "code_quality": 0.15,
    "complexity": 0.10,
    "communication": 0.10,
    "hints": 0.05,
}
MEASURED = ("correctness", "problem_solving", "complexity", "hints")

DIFFICULTIES = ("easy", "medium", "hard")

# Correctness for an unsolved problem: partial credit for the best test ratio.
UNSOLVED_SUBMIT_CREDIT = 0.7  # best submit passed 4/5 → 0.7 * 0.8 = 0.56
UNSOLVED_RUN_CREDIT = 0.3     # never submitted: sample tests only count a little

# Problem solving = half "how many failed submits before accepted", half "how fast".
FAILED_SUBMIT_PENALTY = 0.2              # each failed submit before the accepted one
TIME_BUDGET_MIN = {"easy": 15, "medium": 25, "hard": 40}
SLOWEST_TIME_SCORE = 0.3                 # floor, reached at 2x the budget

# Complexity proxy: the judge's time/memory limits. Every TLE/MLE submit costs this much.
SLOW_SUBMIT_PENALTY = 0.3
MIN_COMPLEXITY_WHEN_SOLVED = 0.4

# Hint component by number of hints used on the problem (0, 1, 2, 3).
HINT_SCORES = (1.0, 0.7, 0.4, 0.0)

# Difficulty Manager thresholds on the 0-100 question score.
STEP_UP_AT = 75
STEP_DOWN_BELOW = 45

# Harder questions count more towards the overall interview score.
DIFFICULTY_WEIGHT = {"easy": 1.0, "medium": 1.5, "hard": 2.0}
