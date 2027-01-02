"""
Phase 6: MCP server for the interview tools.

Exposes the same plain functions the FastAPI app and the LangGraph agent use
(problem bank, sandboxed code judge, knowledge retriever, candidate memory) over
the Model Context Protocol, so any MCP client (Claude Code, Claude Desktop, an
IDE, another agent) can call them. Nothing is reimplemented here: each tool is a
thin wrapper that opens a DB session, calls the existing function and returns JSON.

Run it (stdio transport; the client starts it as a subprocess):
    venv/bin/python mcp_server.py

stdout is the protocol channel: never print() in this process. Expected failures
raise ToolError (the client gets the message); anything else is logged as a crash.
"""
from contextlib import contextmanager
from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

import memory
import problem_bank
import rag
from database import SessionLocal
from executor import evaluate
from models import Problem
from rag.embeddings import embed_query

Language = Literal["python", "cpp", "java"]
Difficulty = Literal["easy", "medium", "hard"]

# Tools only read the DB. Run/submit execute untrusted code, but inside the locked-down
# sandbox, so they're still not "destructive" from the client's point of view.
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
JUDGE = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)

mcp = MCPServer(
    "interview-tools",
    instructions=(
        "Tools from an AI coding-interview platform. Problems come from a curated bank; "
        "run_code checks sample tests, submit_code runs every test including hidden ones "
        "(hidden inputs and expected outputs are never revealed). Verdicts come from real "
        "execution in a sandbox, not from a model: trust them over your own reading of the code."
    ),
)


@contextmanager
def session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _load_problem(db, problem_id: int) -> Problem:
    problem = problem_bank.get_problem(db, problem_id)
    if problem is None:
        raise ToolError(f"No problem with id {problem_id}. Use list_problems to see the ids.")
    return problem


def _judge(problem_id: int, language: str, code: str, include_hidden: bool) -> dict:
    with session() as db:
        problem = _load_problem(db, problem_id)
        if problem.signature is None:
            raise ToolError(f"'{problem.title}' has no test harness, so it can't be executed.")
        result = evaluate(problem.signature, problem.test_cases, language, code, include_hidden)
    return {"problem": problem.title, **result.to_dict()}


@mcp.tool(annotations=READ_ONLY)
def list_problems(difficulty: Difficulty | None = None, topic: str | None = None) -> dict:
    """List interview problems (id, title, difficulty). Optionally filter by difficulty and
    by a topic such as "arrays", "graphs" or "dynamic_programming"."""
    with session() as db:
        query = db.query(Problem).order_by(Problem.id)
        if difficulty:
            query = query.filter(Problem.difficulty == difficulty)
        if topic:
            query = query.filter(Problem.topics.any(topic))
        # Topics are used for filtering but not returned: they'd give the approach away.
        return {"problems": [{"id": p.id, "title": p.title, "difficulty": p.difficulty} for p in query]}


@mcp.tool(annotations=READ_ONLY)
def get_problem(problem_id: int) -> dict:
    """The candidate-facing view of a problem: statement, constraints, sample examples and
    starter code per language. Hidden tests and hints are not included."""
    with session() as db:
        return problem_bank.public_view(_load_problem(db, problem_id))


@mcp.tool(annotations=JUDGE)
def run_code(problem_id: int, language: Language, code: str) -> dict:
    """Run code against the problem's SAMPLE tests in a sandbox. Returns the verdict
    (accepted, wrong_answer, runtime_error, compile_error, time_limit_exceeded, ...),
    passed/total, runtime, memory and per-test input/expected/actual."""
    return _judge(problem_id, language, code, include_hidden=False)


@mcp.tool(annotations=JUDGE)
def submit_code(problem_id: int, language: Language, code: str) -> dict:
    """Judge code against ALL tests, including hidden ones, in a sandbox. Same result
    shape as run_code, but hidden tests only report pass/fail, never their data."""
    return _judge(problem_id, language, code, include_hidden=True)


def _embed(text: str) -> list[float]:
    return embed_query(text)  # indirection so tests can swap the embedding model out


@mcp.tool(annotations=READ_ONLY)
def search_knowledge(query: str, topics: list[str] | None = None, k: int = 3) -> dict:
    """Semantic search over the interview knowledge base (patterns, concepts, pitfalls,
    each with follow-up questions). `method` says whether vector search was used or it
    fell back to topic matching."""
    with session() as db:
        docs, method = rag.retrieve(db, query, topics or [], k=max(1, min(k, 10)), embed=_embed)
    return {"method": method, "docs": docs}


@mcp.tool(annotations=READ_ONLY)
def get_candidate_profile(user_id: int = 1) -> dict:
    """Long-term memory for a candidate: per-topic average scores, weak and strong topics,
    solved problem ids and typical mistakes, computed from past interviews with SQL."""
    with session() as db:
        return memory.get_profile(db, user_id)


@mcp.prompt()
def mock_interview(difficulty: Difficulty = "easy", language: Language = "python") -> str:
    """Start a mock coding interview driven by these tools."""
    return (
        f"Act as a technical interviewer. Use list_problems to pick one {difficulty} problem "
        f"and get_problem to present it. The candidate codes in {language}. Ask for their "
        "approach and its complexity before they code. Never write the solution. When they "
        "share code, call submit_code and explain the verdict it returns. Use search_knowledge "
        "for a good follow-up question once they've solved it."
    )


if __name__ == "__main__":
    mcp.run()  # stdio
