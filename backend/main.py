import os
from datetime import UTC, datetime
from typing import Literal

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from google.genai.errors import APIError
from langchain_core.exceptions import ModelError
from langchain_core.messages import AIMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai._common import GoogleGenerativeAIError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import hints
import memory
import problem_bank
import rag
import scoring
from agent.graph import build_graph
from agent.submission_report import build_report, compact
from database import SessionLocal, get_db
from executor import evaluate
from models import Interview, InterviewQuestion, Problem, Submission

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Model name from .env so a deprecated or overloaded model can be swapped without a code change.
# The defaults (no timeout, 6 retries with backoff) made a busy model hang a request for
# minutes; a bounded timeout turns that into a clear 503 the UI can show.
llm = ChatGoogleGenerativeAI(
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    google_api_key=os.getenv("GOOGLE_API_KEY"),
    timeout=60,
    max_retries=2,
)

LLM_ERRORS = (ModelError, APIError, GoogleGenerativeAIError, httpx.TimeoutException)


async def llm_unavailable(request: Request, exc: Exception):
    """Gemini failures (overloaded, timed out, rate limited) become a 503 with a readable message."""
    return JSONResponse(
        status_code=503,
        content={"detail": f"The AI model didn't respond ({type(exc).__name__}). Please try again in a moment."},
    )


# Registered per class (not for Exception): handlers for specific classes run inside
# the CORS middleware, so the browser can read the 503 instead of seeing a CORS error.
for error_class in LLM_ERRORS:
    app.add_exception_handler(error_class, llm_unavailable)

# Build the graph once at startup — the InMemorySaver checkpointer lives here.
graph = build_graph(llm, SessionLocal)


# --- Request bodies ---

class CreateInterviewBody(BaseModel):
    user_id: int
    language: str
    difficulty: str
    duration: int
    topics: list[str] = []


class MessageBody(BaseModel):
    message: str
    voice: bool = False  # the message is a speech-to-text transcript (Phase 5.5)


class CodeBody(BaseModel):
    language: Literal["python", "cpp", "java"]
    code: str = Field(min_length=1, max_length=50_000)
    voice: bool = False  # reply will be read aloud: ask the evaluator for speakable text


class NextBody(BaseModel):
    voice: bool = False


# --- Helpers ---

def _config(interview_id: int) -> dict:
    return {"configurable": {"thread_id": str(interview_id)}}


def _get_interview(db: Session, interview_id: int) -> Interview:
    interview = db.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    return interview


def _problem_view(db: Session, state: dict) -> dict | None:
    """Public view of the problem currently on the table, for the problem panel + editor."""
    current = state.get("current_problem")
    if not current:
        return None
    problem = problem_bank.get_problem(db, current["id"])
    return problem_bank.public_view(problem) if problem else None


def _turn_response(db: Session, state: dict) -> dict:
    return {
        # .text, not .content: newer Gemini models return a list of content blocks.
        "reply": state["messages"][-1].text,
        "stage": state["stage"],
        "difficulty": state["difficulty"],  # can change after each problem (Difficulty Manager)
        "problem": _problem_view(db, state),
        "knowledge": _knowledge_view(state.get("knowledge")),
    }


def _knowledge_view(knowledge: dict | None) -> dict | None:
    """Which retrieved notes the interviewer had this turn (titles only: the bodies may give the approach away)."""
    if not knowledge or not knowledge.get("docs"):
        return None
    return {
        "key": knowledge["key"],
        "phase": knowledge["phase"],
        "method": knowledge["method"],
        "sources": [{"id": d["id"], "title": d["title"], "kind": d["kind"]} for d in knowledge["docs"]],
    }


def _ensure_active(interview: Interview) -> None:
    if interview.status == "completed":
        raise HTTPException(status_code=409, detail="Interview is already completed.")


def _current_problem(db: Session, interview_id: int) -> Problem:
    """
    The problem on the table comes from the graph state, never from the client,
    so a candidate can't submit against (or get hints for) a different problem.
    """
    snapshot = graph.get_state(_config(interview_id))
    current = (snapshot.values or {}).get("current_problem")
    problem = problem_bank.get_problem(db, current["id"]) if current else None
    if problem is None:
        raise HTTPException(status_code=409, detail="No problem has been presented yet.")
    return problem


def _current_question(db: Session, interview_id: int) -> tuple[Problem, InterviewQuestion]:
    problem = _current_problem(db, interview_id)
    question = problem_bank.get_question(db, interview_id, problem.id)
    if question is None:
        raise HTTPException(status_code=409, detail="No problem has been presented yet.")
    return problem, question


def _finish_interview(db: Session, interview: Interview) -> None:
    """Freezes every unscored question and marks the interview completed. Idempotent."""
    open_questions = db.query(InterviewQuestion).filter_by(interview_id=interview.id, finished_at=None).all()
    for q in open_questions:
        scoring.finalize_question(db, q)
    if interview.status != "completed":
        interview.status = "completed"
        interview.end_time = datetime.now(UTC)
        db.commit()


def _judge(db: Session, interview_id: int, body: CodeBody, kind: str) -> tuple[Problem, dict, dict]:
    """Runs the code, stores a submissions row, returns (problem, result, report)."""
    _ensure_active(_get_interview(db, interview_id))
    problem = _current_problem(db, interview_id)
    if problem.signature is None:
        raise HTTPException(status_code=409, detail="This problem can't be executed.")

    include_hidden = kind == "submit"
    tests_used = [t for t in problem.test_cases if include_hidden or not t.get("hidden")]
    result = evaluate(problem.signature, problem.test_cases, body.language, body.code, include_hidden).to_dict()

    question = problem_bank.get_question(db, interview_id, problem.id)
    db.add(Submission(
        interview_id=interview_id,
        problem_id=problem.id,
        interview_question_id=question.id if question else None,
        kind=kind,
        language=body.language,
        code=body.code,
        status=result["status"],
        passed=result["passed"],
        total=result["total"],
        runtime_ms=result["runtime_ms"],
        memory_kb=result["memory_kb"],
        result=result,
    ))
    if kind == "submit" and result["status"] == "accepted" and question:
        question.solved = True
    db.commit()

    report = build_report(result, tests_used, kind, body.language, body.code)
    return problem, result, report


# --- Routes ---

@app.get("/")
def root():
    return {"status": "ok"}


@app.get("/problems")
def list_problems(db: Session = Depends(get_db)):
    return [problem_bank.public_view(p, with_starter=False) for p in db.query(Problem).order_by(Problem.id)]


@app.get("/problems/{problem_id}")
def get_problem(problem_id: int, db: Session = Depends(get_db)):
    problem = problem_bank.get_problem(db, problem_id)
    if not problem:
        raise HTTPException(status_code=404, detail="Problem not found")
    return problem_bank.public_view(problem)


@app.post("/interviews")
def create_interview(body: CreateInterviewBody, db: Session = Depends(get_db)):
    interview = Interview(
        user_id=body.user_id,
        language=body.language,
        difficulty=body.difficulty,
        duration=body.duration,
        topics=body.topics,
    )
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview


@app.post("/interviews/{interview_id}/start")
def start_interview(interview_id: int, db: Session = Depends(get_db)):
    """
    Called once when the chat UI mounts.
    Initialises the graph state for this interview and returns the interviewer's
    opening message — the candidate hasn't typed anything yet.
    """
    interview = _get_interview(db, interview_id)

    # Idempotent: if this thread already has state (double call, page re-mount),
    # return the latest turn instead of re-seeding and duplicating the history.
    existing = graph.get_state(_config(interview_id)).values
    if existing.get("messages"):
        return _turn_response(db, existing)

    # Long-term memory: what past interviews say about this candidate (SQL, no LLM).
    profile = memory.get_profile(db, interview.user_id, exclude_interview_id=interview_id)

    # Seed state + a silent system trigger so the interviewer says hello first.
    initial_state = {
        "interview_id": interview_id,
        "messages": [HumanMessage(content="[START]")],
        "current_problem": None,
        "asked_problem_ids": [],
        "stage": "intro",
        "difficulty": interview.difficulty,
        "topics": interview.topics or [],
        "language": interview.language,
        "duration": interview.duration,
        "hints_used": 0,
        "pending_submission": None,
        "last_submission": None,
        "problem_hints": 0,
        "pending_next": None,
        "memory": memory.for_state(profile),
        "knowledge": None,
        "voice_mode": False,
    }

    result = graph.invoke(initial_state, config=_config(interview_id))
    return _turn_response(db, result)


@app.post("/interviews/{interview_id}/message")
def send_message(interview_id: int, body: MessageBody, db: Session = Depends(get_db)):
    """
    Main chat endpoint. Appends the candidate's message to the graph state,
    runs stage routing + interviewer, returns AI reply, current stage and problem.
    One interview = one thread_id in the checkpointer.
    """
    interview = _get_interview(db, interview_id)
    _ensure_active(interview)

    result = graph.invoke(
        {"messages": [HumanMessage(content=body.message)], "voice_mode": body.voice},
        config=_config(interview_id),
    )

    # The conversation reached its end: score what's open and close the interview.
    if result["stage"] == "end":
        _finish_interview(db, interview)

    return _turn_response(db, result)


@app.post("/interviews/{interview_id}/run")
def run_code(interview_id: int, body: CodeBody, db: Session = Depends(get_db)):
    """
    Run = sample tests only, quick feedback, no LLM call. The result is still
    recorded in graph state (update_state, no nodes run) so the interviewer
    knows how the candidate is doing on their next chat turn.
    """
    _, result, report = _judge(db, interview_id, body, kind="run")
    graph.update_state(_config(interview_id), {"last_submission": compact(report)})
    return {"result": result}


@app.post("/interviews/{interview_id}/submit")
def submit_code(interview_id: int, body: CodeBody, db: Session = Depends(get_db)):
    """
    Submit = all tests including hidden ones. The judge decides the verdict; then
    the graph routes to the Code Evaluation agent, which explains it in the chat.
    """
    _, result, report = _judge(db, interview_id, body, kind="submit")
    state = graph.invoke({"pending_submission": report, "voice_mode": body.voice}, config=_config(interview_id))
    return {"result": result, "reply": state["messages"][-1].text, "stage": state["stage"]}


@app.get("/interviews/{interview_id}/submissions")
def list_submissions(interview_id: int, db: Session = Depends(get_db)):
    _get_interview(db, interview_id)
    rows = db.query(Submission).filter_by(interview_id=interview_id).order_by(Submission.id).all()
    return [
        {
            "id": s.id, "problem_id": s.problem_id, "kind": s.kind, "language": s.language,
            "status": s.status, "passed": s.passed, "total": s.total,
            "runtime_ms": s.runtime_ms, "memory_kb": s.memory_kb, "created_at": s.created_at,
        }
        for s in rows
    ]


@app.post("/interviews/{interview_id}/hint")
def get_hint(interview_id: int, db: Session = Depends(get_db)):
    """
    Hint agent: the next pre-written hint for the current problem (levels 1-3), no LLM.
    The hint is also written into the conversation (update_state, no nodes run) so the
    interviewer knows what the candidate has already been told.
    """
    _ensure_active(_get_interview(db, interview_id))
    problem, question = _current_question(db, interview_id)
    if question.solved:
        raise HTTPException(status_code=409, detail="You've already solved this problem.")

    hint = hints.give_hint(db, problem, question)
    if hint is None:
        raise HTTPException(status_code=409, detail="No hints left for this problem.")

    config = _config(interview_id)
    state = graph.get_state(config).values
    graph.update_state(config, {
        "messages": [
            HumanMessage(content=f"[The candidate pressed the Hint button: hint {hint['level']}/{hint['total']}]"),
            AIMessage(content=f"Hint {hint['level']}/{hint['total']}: {hint['text']}"),
        ],
        "hints_used": state.get("hints_used", 0) + 1,
        "problem_hints": hint["level"],
    })
    return hint


@app.post("/interviews/{interview_id}/next")
def next_problem(interview_id: int, body: NextBody | None = None, db: Session = Depends(get_db)):
    """
    Moves on to the next problem, solved or not. The Performance Evaluator freezes
    the current question's score; the graph's difficulty_manager node turns that
    score into the next difficulty; question_generator picks the problem.
    """
    _ensure_active(_get_interview(db, interview_id))
    problem, question = _current_question(db, interview_id)
    scored = scoring.finalize_question(db, question)

    state = graph.invoke(
        {
            "pending_next": {"title": problem.title, "score": scored["score"], "hints_used": question.hints_used},
            "voice_mode": bool(body and body.voice),
        },
        config=_config(interview_id),
    )
    return {**_turn_response(db, state), "finished": {"title": problem.title, "score": scored["score"]}}


@app.post("/interviews/{interview_id}/end")
def end_interview(interview_id: int, db: Session = Depends(get_db)):
    """Ends the interview now (no LLM call) and returns the final report."""
    interview = _get_interview(db, interview_id)
    _finish_interview(db, interview)
    config = _config(interview_id)
    if graph.get_state(config).values.get("messages"):
        graph.update_state(config, {"stage": "end"})
    return scoring.interview_report(db, interview)


@app.get("/interviews/{interview_id}/report")
def get_report(interview_id: int, db: Session = Depends(get_db)):
    """Performance report: per-question and per-topic scores. Live while in progress."""
    return scoring.interview_report(db, _get_interview(db, interview_id))


@app.get("/users/{user_id}/profile")
def get_profile(user_id: int, db: Session = Depends(get_db)):
    """Long-term memory: per-topic averages, weak/strong topics, solved problems, typical mistakes."""
    return memory.get_profile(db, user_id)


@app.get("/knowledge/search")
def search_knowledge(q: str, topics: str = "", k: int = 3, db: Session = Depends(get_db)):
    """Debug view of the retriever tool: /knowledge/search?q=...&topics=graphs,bfs"""
    topic_list = [t for t in topics.split(",") if t]
    docs, method = rag.retrieve(db, q, topic_list, k=max(1, min(k, 10)))
    return {"method": method, "docs": docs}
