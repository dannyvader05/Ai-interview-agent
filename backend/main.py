import os
from typing import Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import problem_bank
from agent.graph import build_graph
from agent.submission_report import build_report, compact
from database import SessionLocal, get_db
from executor import evaluate
from models import Interview, Problem, Submission

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

llm = ChatGoogleGenerativeAI(
    model="gemini-3.8-flash",
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)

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


class CodeBody(BaseModel):
    language: Literal["python", "cpp", "java"]
    code: str = Field(min_length=1, max_length=50_000)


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
        "problem": _problem_view(db, state),
    }


def _current_problem(db: Session, interview_id: int) -> Problem:
    """
    The problem to judge against comes from the graph state, never from the client,
    so a candidate can't submit against a different (or easier) problem.
    """
    snapshot = graph.get_state(_config(interview_id))
    current = (snapshot.values or {}).get("current_problem")
    if not current:
        raise HTTPException(status_code=409, detail="No problem has been presented yet.")
    problem = problem_bank.get_problem(db, current["id"])
    if problem is None or problem.signature is None:
        raise HTTPException(status_code=409, detail="This problem can't be executed.")
    return problem


def _judge(db: Session, interview_id: int, body: CodeBody, kind: str) -> tuple[Problem, dict, dict]:
    """Runs the code, stores a submissions row, returns (problem, result, report)."""
    interview = _get_interview(db, interview_id)
    if interview.status == "completed":
        raise HTTPException(status_code=409, detail="Interview is already completed.")
    problem = _current_problem(db, interview_id)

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

    result = graph.invoke({"messages": [HumanMessage(content=body.message)]}, config=_config(interview_id))

    # Mark interview as completed when stage reaches end
    if result["stage"] == "end" and interview.status != "completed":
        interview.status = "completed"
        db.commit()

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
    state = graph.invoke({"pending_submission": report}, config=_config(interview_id))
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
