from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from database import get_db
from models import Problem, Interview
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
    model="gemini-3.6-flash",
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)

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
def create_interview(user_id: int, language: str, difficulty: str, duration: int, db: Session = Depends(get_db)):
    interview = Interview(user_id=user_id, language=language, difficulty=difficulty, duration=duration)
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview

@app.post("/chat")
def chat(message: str):
    response = llm.invoke(message)
    return {"reply": response.content}