"""
Turns a judge result into (a) the compact summary kept in graph state and
(b) the text the Code Evaluation agent reads. Formatting only; no decisions.
"""
import json

MAX_CODE_CHARS = 6000
MAX_VALUE_CHARS = 400


def _short(value) -> str:
    text = json.dumps(value)
    return text if len(text) <= MAX_VALUE_CHARS else text[:MAX_VALUE_CHARS] + "…"


def shape(value) -> str:
    """Describes a value without revealing it: [3, 3] -> "list of 2 ints"."""
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int | float):
        return type(value).__name__
    if isinstance(value, str):
        return f"string of length {len(value)}"
    if isinstance(value, list):
        kinds = sorted({shape(v).split(" ")[0] for v in value})
        inner = f" {kinds[0]}s" if len(kinds) == 1 else ""
        return "empty list" if not value else f"list of {len(value)}{inner}"
    return "null" if value is None else type(value).__name__


def build_report(result: dict, tests_used: list[dict], kind: str, language: str, code: str) -> dict:
    """
    result: EvaluationResult.to_dict(); tests_used: the exact test list judged (same order).
    For a failing HIDDEN test the LLM gets only the input's shape ("nums: list of 4 ints"),
    never the values: a prompt rule not to quote them was broken in 2 of 3 eval runs
    (evals/cases.json: evaluator-hidden-failure-values-secret), so the values never reach it.
    """
    first_bad = next((t for t in result["tests"] if t["status"] != "passed"), None)
    failure = None
    if first_bad is not None:
        src = tests_used[first_bad["index"]]
        hidden = first_bad["hidden"]
        failure = {
            "hidden": hidden,
            "input": {k: shape(v) for k, v in src["input"].items()} if hidden else src["input"],
            "expected": None if hidden else src["output"],
            "actual": None if hidden else first_bad["actual"],
            "error": first_bad["error"],
        }
    return {
        "kind": kind,
        "language": language,
        "status": result["status"],
        "passed": result["passed"],
        "total": result["total"],
        "runtime_ms": result["runtime_ms"],
        "memory_kb": result["memory_kb"],
        "failure": failure,
        "compile_output": (result.get("compile_output") or "")[:2000] or None,
        "error": result.get("error"),
        "code": code[:MAX_CODE_CHARS],
    }


def compact(report: dict) -> dict:
    """What stays in state as last_submission: the facts, without the code."""
    return {k: report[k] for k in ("kind", "language", "status", "passed", "total", "runtime_ms", "memory_kb")}


def as_message(report: dict) -> str:
    """The submission as it appears in the conversation history."""
    lines = [
        f"[Code submission: {report['language']}]",
        f"```{report['language']}\n{report['code']}\n```",
        f"Judge verdict (from actually running the code; authoritative): {report['status']}",
        f"Tests passed: {report['passed']}/{report['total']}",
    ]
    if report["runtime_ms"] is not None:
        lines.append(f"Runtime: {report['runtime_ms']} ms, peak memory: {(report['memory_kb'] or 0) // 1024} MB")
    if report["compile_output"]:
        lines.append(f"Compiler output:\n{report['compile_output']}")
    f = report["failure"]
    if f:
        if f["hidden"]:
            sizes = ", ".join(f"{k}: {v}" for k, v in f["input"].items())
            lines.append(f"First failing test is HIDDEN (values withheld, input shape only): {sizes}")
        else:
            lines.append(f"First failing test: input={_short(f['input'])} expected={_short(f['expected'])}")
        if f["error"]:
            lines.append(f"Error: {f['error']}")
        elif not f["hidden"]:
            lines.append(f"Candidate's output: {_short(f['actual'])}")
    return "\n".join(lines)
