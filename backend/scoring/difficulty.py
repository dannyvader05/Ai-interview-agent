"""
Difficulty Manager: a scoring function decides the next problem's difficulty.
No LLM: the same performance always gives the same next step, and the reason
is a sentence we can show the candidate.
"""
from . import config


def next_difficulty(current: str, score: float, hints_used: int) -> tuple[str, str]:
    """
    score: the finished question's 0-100 score.
    Returns (next difficulty, reason). Steps at most one level at a time.
    """
    levels = config.DIFFICULTIES
    i = levels.index(current)

    if score >= config.STEP_UP_AT and hints_used < len(config.HINT_SCORES) - 1:
        if i + 1 < len(levels):
            return levels[i + 1], f"scored {score:g} (>= {config.STEP_UP_AT}): stepping up"
        return current, f"scored {score:g}: already at the hardest level"

    if score < config.STEP_DOWN_BELOW:
        if i > 0:
            return levels[i - 1], f"scored {score:g} (< {config.STEP_DOWN_BELOW}): stepping down"
        return current, f"scored {score:g}: already at the easiest level"

    if score >= config.STEP_UP_AT:
        return current, f"scored {score:g} but needed every hint: staying at {current}"
    return current, f"scored {score:g}: staying at {current}"
