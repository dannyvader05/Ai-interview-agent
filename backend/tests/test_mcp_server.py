"""
Phase 6: the MCP server, tested through a real MCP client.

Client(mcp) connects in-process, so each call goes through the protocol (tool
listing, JSON-schema argument validation, result encoding) exactly as Claude
Code or Claude Desktop would, minus the subprocess. Needs Postgres (seeded);
the judge tests also need Docker.
"""
import asyncio
import json

import pytest
from mcp import Client

import mcp_server
from tests.reference_solutions import SOLUTIONS
from tests.test_executor import _docker_up

needs_docker = pytest.mark.skipif(not _docker_up(), reason="Docker is not running")


def call(tool: str, args: dict | None = None):
    """Calls one tool over MCP; returns (is_error, decoded JSON or text)."""
    async def go():
        async with Client(mcp_server.mcp) as client:
            return await client.call_tool(tool, args or {})

    result = asyncio.run(go())
    text = "".join(block.text for block in result.content if block.type == "text")
    try:
        return result.is_error, json.loads(text)
    except json.JSONDecodeError:
        return result.is_error, text


def problem_id(title: str) -> int:
    _, found = call("list_problems")
    return next(p["id"] for p in found["problems"] if p["title"] == title)


def test_server_lists_all_tools_and_the_prompt():
    async def go():
        async with Client(mcp_server.mcp) as client:
            tools = await client.list_tools()
            prompts = await client.list_prompts()
            return tools.tools, prompts.prompts

    tools, prompts = asyncio.run(go())
    assert {t.name for t in tools} == {
        "list_problems", "get_problem", "run_code", "submit_code", "search_knowledge", "get_candidate_profile",
    }
    run_tool = next(t for t in tools if t.name == "run_code")
    assert run_tool.input_schema["properties"]["language"]["enum"] == ["python", "cpp", "java"]
    assert [p.name for p in prompts] == ["mock_interview"]


def test_list_problems_filters_and_hides_topics():
    _, easy = call("list_problems", {"difficulty": "easy"})
    easy = easy["problems"]
    assert easy and all(p["difficulty"] == "easy" for p in easy)
    assert all("topics" not in p for p in easy)
    _, graphs = call("list_problems", {"topic": "graphs"})
    assert "Number of Islands" in {p["title"] for p in graphs["problems"]}


def test_get_problem_is_the_public_view():
    _, problem = call("get_problem", {"problem_id": problem_id("Two Sum")})
    assert problem["title"] == "Two Sum" and "python" in problem["starter_code"]
    for secret in ("test_cases", "hints", "topics", "expected_complexity"):
        assert secret not in problem


def test_unknown_problem_is_a_tool_error():
    is_error, text = call("get_problem", {"problem_id": 999_999})
    assert is_error and "list_problems" in text


def test_bad_language_is_rejected_by_the_schema():
    is_error, _ = call("run_code", {"problem_id": 1, "language": "ruby", "code": "x"})
    assert is_error


@needs_docker
def test_submit_judges_all_tests_in_the_sandbox():
    pid = problem_id("Two Sum")
    _, result = call("submit_code", {"problem_id": pid, "language": "python", "code": SOLUTIONS["python"]["Two Sum"]})
    assert result["status"] == "accepted" and result["passed"] == result["total"]
    assert any(t["hidden"] for t in result["tests"])


@needs_docker
def test_hidden_tests_never_leak_through_mcp():
    wrong = "class Solution:\n    def twoSum(self, nums, target):\n        return [0, 0]\n"
    _, result = call("submit_code", {"problem_id": problem_id("Two Sum"), "language": "python", "code": wrong})
    assert result["status"] == "wrong_answer"
    for t in result["tests"]:
        if t["hidden"]:
            assert t["input"] is None and t["expected"] is None and t["actual"] is None


@needs_docker
def test_run_uses_sample_tests_only():
    pid = problem_id("Two Sum")
    _, result = call("run_code", {"problem_id": pid, "language": "python", "code": SOLUTIONS["python"]["Two Sum"]})
    assert result["status"] == "accepted" and not any(t["hidden"] for t in result["tests"])


def test_search_knowledge_falls_back_without_embeddings(monkeypatch):
    def offline(_text):
        raise RuntimeError("no network in tests")

    monkeypatch.setattr(mcp_server, "embed_query", offline)
    _, found = call("search_knowledge", {"query": "hash map lookup", "topics": ["hashing"], "k": 2})
    assert found["method"] == "topic" and 1 <= len(found["docs"]) <= 2


def test_candidate_profile_has_memory_fields():
    _, profile = call("get_candidate_profile", {"user_id": 1})
    assert {"weak_topics", "strong_topics", "solved_problem_ids"} <= profile.keys()
