"""
Phase 5: RAG (query building, prompt sections, retriever node, pgvector retrieval)
and long-term memory (SQL profile, memory-aware problem picking).
DB tests skip when Postgres isn't running; none of them call Gemini.
"""
from datetime import UTC, datetime, timedelta

import pytest

from agent.nodes import interviewer_prompt, knowledge_section, make_knowledge_retriever, memory_section
from rag import build_query, retrieval_phase

PROBLEM = {"id": 15, "title": "Binary Search", "description": "Find target in a sorted array.",
           "difficulty": "easy", "topics": ["arrays", "binary_search"]}
MEMORY = {"interviews": 4, "weak_topics": ["graphs"], "strong_topics": ["arrays"], "solved_problem_ids": [1],
          "mistakes": [{"status": "time_limit_exceeded", "label": "Too slow (time limit exceeded)", "count": 3}],
          "avg_hints_per_question": 1.5}
DOC = {"id": "midpoint-overflow", "title": "Integer overflow in the midpoint", "kind": "pitfall",
       "topics": ["binary_search"], "body": "lo + (hi - lo) / 2 avoids overflow.",
       "follow_ups": ["Why can (lo + hi) / 2 overflow in Java?"], "distance": 0.2}


def base_state(**overrides):
    state = {"stage": "follow_up", "current_problem": PROBLEM, "language": "java", "difficulty": "easy",
             "duration": 30, "problem_hints": 0, "last_submission": None, "memory": None, "knowledge": None,
             "messages": []}
    return {**state, **overrides}


# --- query + phases ---

def test_retrieval_phase():
    assert [retrieval_phase(s) for s in ("intro", "problem", "discussion", "coding", "follow_up", "wrap_up", "end")] == [
        None, None, "discussion", "discussion", "follow_up", "follow_up", None]


def test_query_reflects_result_and_memory():
    plain = build_query(PROBLEM, "follow_up", None, None)
    personal = build_query(PROBLEM, "follow_up", {"status": "accepted", "language": "java"}, MEMORY)
    assert "Binary Search" in plain and "follow-up" in plain
    assert "accepted in java" in personal
    assert "weak at: graphs" in personal and "Too slow" in personal
    assert "weak at" not in plain


# --- prompt sections: retrieval actually changes what the interviewer is told ---

def test_follow_up_bank_in_prompt():
    knowledge = {"key": "15:follow_up", "phase": "follow_up", "method": "vector", "docs": [DOC]}
    section = knowledge_section(knowledge, "follow_up")
    assert "FOLLOW-UP BANK" in section and "Why can (lo + hi) / 2 overflow in Java?" in section
    with_rag = interviewer_prompt(base_state(knowledge=knowledge))
    without = interviewer_prompt(base_state())
    assert "Why can (lo + hi) / 2 overflow" in with_rag and "Why can (lo + hi) / 2 overflow" not in without


def test_discussion_notes_must_not_be_revealed():
    knowledge = {"key": "15:discussion", "phase": "discussion", "method": "vector", "docs": [DOC]}
    section = knowledge_section(knowledge, "discussion")
    assert "REFERENCE NOTES" in section and "NEVER reveal" in section
    assert knowledge_section(None, "follow_up") == ""


def test_memory_section():
    assert memory_section(None) == ""
    text = memory_section(MEMORY)
    assert "4 past interview" in text and "graphs" in text and "Too slow (time limit exceeded) x3" in text
    assert "Candidate history" in interviewer_prompt(base_state(memory=MEMORY))


# --- retriever node: runs once per problem + phase ---

class FakeSession:
    def close(self):
        pass


def test_retriever_node_caches_per_phase():
    calls = []

    def fake_retrieve(db, query, topics):
        calls.append((query, sorted(topics)))
        return [DOC], "vector"

    node = make_knowledge_retriever(FakeSession, retrieve_fn=fake_retrieve)
    update = node(base_state(stage="follow_up", memory=MEMORY))
    assert update["knowledge"]["key"] == "15:follow_up" and update["knowledge"]["docs"] == [DOC]
    assert calls[0][1] == ["arrays", "binary_search", "graphs"]  # problem topics + weak topics

    assert node(base_state(stage="follow_up", knowledge=update["knowledge"])) == {}  # cached
    assert node(base_state(stage="intro")) == {}                                     # no retrieval
    assert node(base_state(stage="coding", knowledge=update["knowledge"]))["knowledge"]["key"] == "15:discussion"
    assert len(calls) == 2


# --- DB-backed ---

@pytest.fixture
def db():
    from sqlalchemy.exc import OperationalError

    from database import SessionLocal
    from models import Problem

    session = SessionLocal()
    try:
        session.query(Problem).first()
    except OperationalError:
        pytest.skip("Postgres is not running")
    yield session
    session.close()


def test_vector_retrieval_and_topic_fallback(db):
    from models import KnowledgeDoc
    from rag import retrieve

    target = db.get(KnowledgeDoc, "topological-sort")
    if target is None or target.embedding is None:
        pytest.skip("knowledge base not indexed (python -m rag.index)")
    vector = [float(x) for x in target.embedding]

    docs, method = retrieve(db, "anything", ["graphs"], k=3, embed=lambda q: vector)
    assert method == "vector" and docs[0]["id"] == "topological-sort" and docs[0]["distance"] < 1e-6

    def broken(_):
        raise RuntimeError("Gemini is down")

    docs, method = retrieve(db, "anything", ["topological_sort"], k=3, embed=broken)
    assert method == "topic" and docs and all("topological_sort" in d["topics"] for d in docs)


def test_memory_profile_from_history(db):
    import memory
    from models import Interview, InterviewQuestion, Problem, Submission

    user_id = 990_001  # a throwaway user, removed at the end
    by_title = {p.title: p for p in db.query(Problem)}
    t0 = datetime.now(UTC) - timedelta(days=2)
    created = []
    try:
        def interview_with(title, score, solved, statuses, errors=()):
            iv = Interview(user_id=user_id, language="python", difficulty="easy", duration=30, topics=[])
            db.add(iv)
            db.commit()
            created.append(iv)
            p = by_title[title]
            q = InterviewQuestion(interview_id=iv.id, problem_id=p.id, position=1, asked_at=t0, solved=solved,
                                  hints_used=2, finished_at=t0 + timedelta(minutes=20), score=score)
            db.add(q)
            db.commit()
            for i, status in enumerate(statuses):
                error = errors[i] if i < len(errors) else None
                db.add(Submission(interview_id=iv.id, problem_id=p.id, interview_question_id=q.id, kind="submit",
                                  language="python", code="x", status=status, passed=0, total=5,
                                  result={"tests": [{"error": error}]}))
            db.commit()
            return iv

        interview_with("Number of Islands", 30.0, False, ["runtime_error", "runtime_error"],
                       ["IndexError: list index out of range (line 4)", "RecursionError: maximum recursion depth (line 9)"])
        interview_with("Binary Search", 95.0, True, ["wrong_answer", "accepted"])
        current = interview_with("Two Sum", 10.0, False, ["time_limit_exceeded"] * 5)

        profile = memory.get_profile(db, user_id, exclude_interview_id=current.id)
        assert profile["interviews"] == 2
        assert profile["weak_topics"][:1] == ["bfs"] and "graphs" in profile["weak_topics"]
        assert set(profile["strong_topics"]) == {"arrays", "binary_search"}  # Binary Search has both tags
        assert profile["solved_problem_ids"] == [by_title["Binary Search"].id]
        labels = {m["status"]: m["label"] for m in profile["mistakes"]}
        assert "time_limit_exceeded" not in labels  # only in the excluded (current) interview
        assert "IndexError" in labels["runtime_error"] and "RecursionError" in labels["runtime_error"]
        assert profile["avg_hints_per_question"] == 2.0

        slim = memory.for_state(profile)
        assert slim["weak_topics"] == profile["weak_topics"] and "topics" not in slim
        assert memory.for_state(memory.get_profile(db, 990_002)) is None  # new candidate
    finally:
        for iv in created:
            db.delete(iv)  # cascades to questions and submissions
        db.commit()


def test_pick_problem_prefers_unsolved(db):
    import problem_bank

    first = problem_bank.pick_problem(db, "easy", [], [])
    second = problem_bank.pick_problem(db, "easy", [], [], seen_ids=[first.id])
    assert second.id != first.id and second.difficulty == "easy"
    # Soft preference: if everything left was solved before, it still returns a problem.
    easy_ids = [p.id for p in db.query(type(first)).filter_by(difficulty="easy")]
    assert problem_bank.pick_problem(db, "easy", [], [], seen_ids=easy_ids).difficulty == "easy"


# --- stage guard (bug found in the Phase 5 live test) ---

def test_clamp_stage_never_skips_or_goes_back():
    from agent.nodes import clamp_stage

    assert clamp_stage("intro", "discussion") == "problem"   # the LLM skipped a stage
    assert clamp_stage("intro", "end") == "problem"
    assert clamp_stage("coding", "discussion") == "coding"    # backwards
    assert clamp_stage("problem", "discussion") == "discussion"
    assert clamp_stage("follow_up", "follow_up") == "follow_up"


def test_any_problem_stage_without_a_problem_fetches_one():
    from agent.graph import route_after_stage_router

    for stage in ("problem", "discussion", "coding", "follow_up"):
        assert route_after_stage_router({"stage": stage, "current_problem": None}) == "question_generator"
    assert route_after_stage_router({"stage": "intro", "current_problem": None}) == "knowledge_retriever"
    assert route_after_stage_router({"stage": "discussion", "current_problem": PROBLEM}) == "knowledge_retriever"


# --- Phase 5.5: voice mode ---

def test_voice_mode_changes_both_prompts():
    from agent.nodes import VOICE_RULES

    assert VOICE_RULES not in interviewer_prompt(base_state())
    spoken = interviewer_prompt(base_state(voice_mode=True))
    assert VOICE_RULES in spoken and "read aloud" in spoken


def test_voice_flag_reaches_the_code_evaluator_prompt():
    from langchain_core.messages import AIMessage

    from agent.nodes import VOICE_RULES, make_code_evaluator

    seen = []

    class FakeLLM:
        def invoke(self, messages):
            seen.append(messages[0].content)
            return AIMessage(content="ok")

    report = {"kind": "submit", "language": "python", "status": "accepted", "passed": 5, "total": 5,
              "runtime_ms": 3.0, "memory_kb": 9000, "failure": None, "compile_output": None, "error": None,
              "code": "pass"}
    evaluator = make_code_evaluator(FakeLLM())
    evaluator(base_state(stage="coding", pending_submission=report, voice_mode=True))
    evaluator(base_state(stage="coding", pending_submission=report, voice_mode=False))
    assert VOICE_RULES in seen[0] and VOICE_RULES not in seen[1]
