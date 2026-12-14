"""
The judge: runs a submission against a problem's test cases and decides the
verdict. Pure code, no LLM. The LLM only *explains* the verdict afterwards.

Verdicts (same idea as LeetCode / Codeforces):
  accepted, wrong_answer, compile_error, runtime_error,
  time_limit_exceeded, memory_limit_exceeded, internal_error (our fault, not theirs)

The verdict comes from the FIRST test that didn't pass, in test order.
"""
import json
from dataclasses import asdict, dataclass, field

from . import sandbox
from .drivers import cpp_driver, java_driver, python_driver
from .signature import validate

DRIVERS = {"python": python_driver, "cpp": cpp_driver, "java": java_driver}
SUPPORTED_LANGUAGES = tuple(DRIVERS)

SIGNAL_NAMES = {134: "Aborted (SIGABRT)", 136: "Floating point exception (SIGFPE)", 139: "Segmentation fault (SIGSEGV)"}


@dataclass
class TestResult:
    index: int
    hidden: bool
    status: str                 # passed | failed | error | not_run
    runtime_ms: float | None = None
    input: dict | None = None   # None for hidden tests: the candidate never sees them
    expected: object = None
    actual: object = None
    error: str | None = None


@dataclass
class EvaluationResult:
    status: str
    passed: int
    total: int
    runtime_ms: float | None = None   # sum of time inside the candidate's function
    memory_kb: int | None = None      # peak resident memory of the run
    tests: list[TestResult] = field(default_factory=list)
    compile_output: str | None = None
    stdout: str = ""                  # whatever the candidate printed (debugging aid)
    error: str | None = None          # top-level message for crashes / infra problems

    def to_dict(self) -> dict:
        return asdict(self)


def starter_code(signature: dict) -> dict[str, str]:
    return {lang: driver.starter(signature) for lang, driver in DRIVERS.items()}


def _canonical(value, signature: dict) -> str:
    """JSON text for comparison. Strict: true != 1, [1,2] != [2,1] (unless unordered)."""
    if signature.get("compare") == "unordered" and isinstance(value, list):
        value = sorted(value, key=lambda v: json.dumps(v, sort_keys=True))
    return json.dumps(value, sort_keys=True)


def _parse_lines(text: str) -> tuple[dict[int, dict], int | None]:
    by_index, memory_kb = {}, None
    for line in text.splitlines():
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue  # a half-written line from a crash mid-write
        if obj.get("type") == "test" and isinstance(obj.get("i"), int):
            by_index[obj["i"]] = obj
        elif obj.get("type") == "meta":
            memory_kb = obj.get("memory_kb")
    return by_index, memory_kb


def _is_memory_error(msg: str) -> bool:
    return "MemoryError" in msg or "OutOfMemoryError" in msg or "bad_alloc" in msg


def evaluate(signature: dict, test_cases: list[dict], language: str, code: str, include_hidden: bool) -> EvaluationResult:
    """
    The code-executor tool. Plain function in, plain data out, so it can later be
    wrapped as an MCP tool without changes.
    """
    if language not in DRIVERS:
        raise ValueError(f"unsupported language: {language}")
    validate(signature)

    tests = [t for t in test_cases if include_hidden or not t.get("hidden")]
    filename, source = DRIVERS[language].build(signature, code, tests)
    raw = sandbox.run_in_sandbox(language, filename, source)

    if raw.infra_error:
        return EvaluationResult("internal_error", 0, len(tests), error=raw.infra_error)
    if raw.exit_code == sandbox.EXIT_COMPILE_ERROR:
        return EvaluationResult("compile_error", 0, len(tests), compile_output=raw.output)

    by_index, memory_kb = _parse_lines(raw.results_text)
    results: list[TestResult] = []
    verdict = None
    for i, t in enumerate(tests):
        hidden = bool(t.get("hidden"))
        tr = TestResult(index=i, hidden=hidden, status="not_run")
        if not hidden:
            tr.input, tr.expected = t["input"], t["output"]
        got = by_index.get(i)

        if got is None:
            # No result line: the process died or timed out before reaching this test.
            if verdict is None:
                verdict = _death_verdict(raw)
                tr.error = _death_message(raw)
        elif "error" in got:
            tr.status, tr.error = "error", got["error"]
            verdict = verdict or ("memory_limit_exceeded" if _is_memory_error(got["error"]) else "runtime_error")
        else:
            tr.runtime_ms = got.get("ms")
            if _canonical(got["actual"], signature) == _canonical(t["output"], signature):
                tr.status = "passed"
            else:
                tr.status = "failed"
                verdict = verdict or "wrong_answer"
            if not hidden:
                tr.actual = got["actual"]
        results.append(tr)

    passed = sum(r.status == "passed" for r in results)
    if verdict is None:
        # Every test produced a passing result; a non-zero exit after that (e.g. a
        # crash in a destructor) still counts as a runtime error.
        verdict = "accepted" if raw.exit_code == 0 else _death_verdict(raw)

    timings = [r.runtime_ms for r in results if r.runtime_ms is not None]
    top_error = next((r.error for r in results if r.error), None)
    return EvaluationResult(
        status=verdict,
        passed=passed,
        total=len(tests),
        runtime_ms=round(sum(timings), 3) if timings else None,
        memory_kb=memory_kb,
        tests=results,
        stdout=raw.output,
        error=top_error if verdict != "accepted" else None,
    )


def _death_verdict(raw: sandbox.SandboxResult) -> str:
    if raw.timed_out or raw.exit_code == sandbox.EXIT_TIMEOUT:
        return "time_limit_exceeded"
    if raw.exit_code == sandbox.EXIT_KILLED:
        return "memory_limit_exceeded"
    return "runtime_error"


def _death_message(raw: sandbox.SandboxResult) -> str:
    if raw.timed_out or raw.exit_code == sandbox.EXIT_TIMEOUT:
        return "Time limit exceeded."
    if raw.exit_code == sandbox.EXIT_KILLED:
        return "Killed: memory limit exceeded."
    if raw.exit_code in SIGNAL_NAMES:
        return SIGNAL_NAMES[raw.exit_code]
    tail = raw.output.strip().splitlines()[-1:] if raw.output.strip() else []
    return f"Process exited with code {raw.exit_code}" + (f": {tail[0]}" if tail else "")
