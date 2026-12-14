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


def build_report(result: dict, tests_used: list[dict], kind: str, language: str, code: str) -> dict:
    """
    result: EvaluationResult.to_dict(); tests_used: the exact test list judged (same order),
    which lets us recover the input of a failing HIDDEN test for the LLM only.
    """
    first_bad = next((t for t in result["tests"] if t["status"] != "passed"), None)
    failure = None
    if first_bad is not None:
        src = tests_used[first_bad["index"]]
        failure = {
            "hidden": first_bad["hidden"],
            "input": src["input"],
            "expected": src["output"],
            "actual": first_bad["actual"],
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
        label = "First failing test (HIDDEN from the candidate: do not quote its values)" if f["hidden"] else "First failing test"
        lines.append(f"{label}: input={_short(f['input'])} expected={_short(f['expected'])}")
        if f["error"]:
            lines.append(f"Error: {f['error']}")
        elif f["actual"] is not None or not f["hidden"]:
            lines.append(f"Candidate's output: {_short(f['actual'])}")
    return "\n".join(lines)
