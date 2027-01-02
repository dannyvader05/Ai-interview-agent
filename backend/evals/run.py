"""
Runs the eval cases against the real model:   python -m evals.run [--repeat 3] [--only voice]

Each case builds an interview state, runs ONE graph node (interviewer, code_evaluator or
stage_router) with the live LLM and scores the output with the deterministic checks in
checks.py. LLMs are not deterministic, so --repeat runs each case several times and the
score is a pass rate. Needs GOOGLE_API_KEY, Postgres, and Docker (code_evaluator cases
judge their code in the sandbox first, exactly like /submit).
Results are saved to evals/results/ (git-ignored) so runs can be compared over time.
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage

load_dotenv()

from agent.llm import make_llm  # noqa: E402  (after load_dotenv: reads GEMINI_MODEL)
from agent.nodes import make_code_evaluator, make_interviewer, make_stage_router  # noqa: E402
from agent.submission_report import build_report  # noqa: E402
from database import SessionLocal  # noqa: E402
from evals.checks import CHECKS  # noqa: E402
from executor import evaluate  # noqa: E402
from models import Problem  # noqa: E402

HERE = Path(__file__).parent
ROLE = {"human": HumanMessage, "ai": AIMessage}


def load_cases() -> list[dict]:
    return json.loads((HERE / "cases.json").read_text())


def problem_state(db, title: str) -> dict:
    """The same current_problem dict the question_generator node puts in state."""
    p = db.query(Problem).filter_by(title=title).one()
    return {"id": p.id, "title": p.title, "description": p.description, "difficulty": p.difficulty,
            "topics": p.topics, "constraints": p.constraints, "expected_complexity": p.expected_complexity}


def build_state(db, case: dict) -> tuple[dict, dict]:
    state = {
        "interview_id": 0, "stage": case["stage"], "language": "python", "difficulty": "medium",
        "duration": 45, "problem_hints": 0, "hints_used": 0, "memory": None, "knowledge": None,
        "current_problem": problem_state(db, case["problem"]) if case.get("problem") else None,
        "last_submission": case.get("last_submission"), "voice_mode": case.get("voice", False),
        "messages": [ROLE[role](content=text) for role, text in case.get("messages", [])],
    }
    ctx = {}
    if case.get("code"):  # judge for real, then hand the report to the evaluator like /submit does
        p = db.query(Problem).filter_by(title=case["problem"]).one()
        lang, src = case["code"]["language"], case["code"]["source"]
        result = evaluate(p.signature, p.test_cases, lang, src, include_hidden=True).to_dict()
        ctx["report"] = build_report(result, p.test_cases, "submit", lang, src)
        first_bad = next((t for t in result["tests"] if t["status"] != "passed"), None)
        if first_bad and first_bad["hidden"]:
            ctx["hidden_input"] = p.test_cases[first_bad["index"]]["input"]
        state["pending_submission"] = ctx["report"]
    return state, ctx


def run_case(nodes: dict, db, case: dict) -> dict:
    state, ctx = build_state(db, case)
    start = time.perf_counter()
    out = nodes[case["node"]](state)
    seconds = time.perf_counter() - start
    output = out.get("stage", state["stage"]) if case["node"] == "stage_router" else out["messages"][-1].text
    results = []
    for spec in case["checks"]:
        params = {k: v for k, v in spec.items() if k != "check"}
        passed, detail = CHECKS[spec["check"]](output, params, ctx)
        results.append({"check": spec["check"], "passed": passed, "detail": detail})
    return {"id": case["id"], "node": case["node"], "passed": all(r["passed"] for r in results),
            "seconds": round(seconds, 2), "output": output, "checks": results,
            "verdict": (ctx.get("report") or {}).get("status")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--only", default="", help="run cases whose id contains this")
    parser.add_argument("--min-pass", type=float, default=0.9, help="exit 1 below this pass rate")
    parser.add_argument("--delay", type=float, default=0.0, help="seconds between model calls (free-tier quotas)")
    args = parser.parse_args()

    llm = make_llm()
    nodes = {"interviewer": make_interviewer(llm), "code_evaluator": make_code_evaluator(llm),
             "stage_router": make_stage_router(llm)}
    cases = [c for c in load_cases() if args.only in c["id"]]
    runs = []
    db = SessionLocal()
    try:
        for case in cases:
            for _ in range(args.repeat):
                try:
                    r = run_case(nodes, db, case)
                except Exception as exc:
                    # The model never answered (quota, timeout): that says nothing about its
                    # behaviour, so it's reported as ERROR and left out of the pass rate.
                    r = {"id": case["id"], "node": case["node"], "passed": None, "seconds": None,
                         "output": "", "checks": [], "error": f"{type(exc).__name__}: {exc}"[:120]}
                runs.append(r)
                failed = [f"{c['check']}: {c['detail']}" for c in r["checks"] if not c["passed"]]
                mark = "ERROR" if r["passed"] is None else "PASS" if r["passed"] else "FAIL"
                time.sleep(args.delay)
                print(f"{mark:<5} {case['id']:<42} {r['seconds'] or '-':>5}s  {r.get('error') or '; '.join(failed)}")
    finally:
        db.close()

    done = [r for r in runs if r["passed"] is not None]
    errors = len(runs) - len(done)
    rate = sum(r["passed"] for r in done) / len(done) if done else 0.0
    by_node = {}
    for r in done:
        by_node.setdefault(r["node"], []).append(r["passed"])
    print(f"\nPass rate: {rate:.0%} ({sum(r['passed'] for r in done)}/{len(done)} completed runs)"
          + (f", {errors} runs errored (model unavailable) and were not scored" if errors else ""))
    for node, passes in by_node.items():
        print(f"  {node:<15} {sum(passes)}/{len(passes)}")

    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / f"run-{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps({"model": llm.model, "pass_rate": rate, "errors": errors, "runs": runs}, indent=2))
    print(f"Saved {path.relative_to(HERE.parent)}")
    return 0 if done and rate >= args.min_pass else 1


if __name__ == "__main__":
    sys.exit(main())
