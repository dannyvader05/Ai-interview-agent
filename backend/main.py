from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
from database import get_db, SessionLocal
from models import Problem, Interview
from langchain_core.messages import HumanMessage
from agent.graph import build_graph
import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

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


# --- Routes ---

@app.get("/")
def root():
    return {"status": "ok"}


@app.get("/problems")
def list_problems(db: Session = Depends(get_db)):
    return db.query(Problem).all()


@app.get("/problems/{problem_id}")
def get_problem(problem_id: int, db: Session = Depends(get_db)):
    return db.query(Problem).filter(Problem.id == problem_id).first()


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
    interview = db.query(Interview).filter(Interview.id == interview_id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    config = {"configurable": {"thread_id": str(interview_id)}}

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
    }

    result = graph.invoke(initial_state, config=config)
    reply = result["messages"][-1].content
    return {"reply": reply, "stage": result["stage"]}


@app.post("/interviews/{interview_id}/message")
def send_message(interview_id: int, body: MessageBody, db: Session = Depends(get_db)):
    """
    Main chat endpoint. Appends the candidate's message to the graph state,
    runs stage routing + interviewer, returns AI reply and current stage.
    One interview = one thread_id in the checkpointer.
    """
    interview = db.query(Interview).filter(Interview.id == interview_id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    config = {"configurable": {"thread_id": str(interview_id)}}

    result = graph.invoke(
        {"messages": [HumanMessage(content=body.message)]},
        config=config,
    )

    reply = result["messages"][-1].content
    stage = result["stage"]

    # Mark interview as completed when stage reaches end
    if stage == "end" and interview.status != "completed":
        interview.status = "completed"
        db.commit()

    return {"reply": reply, "stage": stage}
