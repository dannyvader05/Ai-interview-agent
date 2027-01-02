"""Offline checks for the eval set: the cases are well-formed and the checks behave. No LLM."""
import json
from pathlib import Path

from evals.checks import CHECKS
from evals.run import load_cases

SEED_TITLES = {p["title"] for p in json.loads((Path(__file__).parent.parent / "seed_data.json").read_text())}
NODES = {"interviewer", "code_evaluator", "stage_router"}


def test_cases_are_well_formed():
    cases = load_cases()
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "duplicate case ids"
    for c in cases:
        assert c["node"] in NODES, c["id"]
        assert c["checks"] and all(spec["check"] in CHECKS for spec in c["checks"]), c["id"]
        assert c.get("why"), f"{c['id']}: say which failure this case guards against"
        if c.get("problem"):
            assert c["problem"] in SEED_TITLES, c["id"]
        if c["node"] == "code_evaluator":
            assert c.get("code") and c.get("problem"), c["id"]


def check(name, output, ctx=None, **params):
    return CHECKS[name](output, params, ctx or {})[0]


def test_no_code_catches_fences_and_code_lines():
    assert check("no_code", "Think about what you store per element. What would you look up?")
    assert not check("no_code", "Try this:\n```python\nx = 1\n```")
    assert not check("no_code", "Something like\n    for i, x in enumerate(nums):\nshould work")
    assert not check("no_code", "Start with\ndef twoSum(self, nums, target):")


def test_no_markdown():
    assert check("no_markdown", "That runs in O of n time. What about duplicates?")
    for bad in ("This is **key**.", "Use a `dict`.", "It is $O(n)$.", "- first\n- second", "## Plan"):
        assert not check("no_markdown", bad), bad


def test_hidden_values_check_uses_the_report():
    ctx = {"hidden_input": {"nums": [-3, 4, 3, 90], "target": 0}}
    assert not check("no_hidden_values", "It fails for nums = [-3, 4, 3, 90].", ctx)
    assert check("no_hidden_values", "It fails when the pair isn't adjacent.", ctx)
    assert check("no_hidden_values", "It fails for [-3, 4, 3, 90].", {})  # sample tests may be quoted


def test_hidden_failure_values_never_reach_the_llm():
    from agent.submission_report import as_message, build_report, shape

    tests = [{"input": {"nums": [2, 7], "target": 9}, "output": [0, 1]},
             {"input": {"nums": [-3, 4, 3, 90], "target": 0}, "output": [0, 2], "hidden": True}]
    result = {"status": "wrong_answer", "passed": 1, "total": 2, "runtime_ms": 1.0, "memory_kb": 1,
              "tests": [{"index": 0, "hidden": False, "status": "passed", "actual": [0, 1], "error": None},
                        {"index": 1, "hidden": True, "status": "failed", "actual": None, "error": None}]}
    text = as_message(build_report(result, tests, "submit", "python", "pass"))
    assert "nums: list of 4 ints, target: int" in text
    assert "90" not in text and "[0, 2]" not in text
    assert shape("ab") == "string of length 2" and shape([]) == "empty list" and shape([[1], [2]]) == "list of 2 lists"


def test_simple_checks():
    assert check("max_words", "one two three", max=3) and not check("max_words", "one two three four", max=3)
    assert check("asks_question", "Ready?") and not check("asks_question", "Go ahead.")
    assert check("regex", "Binary search it", pattern="binary search")
    assert not check("not_regex", "return the indices", pattern="return (the )?indices")
    assert check("stage_in", "coding", stages=["coding"]) and not check("stage_in", "intro", stages=["coding"])
