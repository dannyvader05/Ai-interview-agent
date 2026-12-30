from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY  # Postgres ARRAY, not generic: it has .overlap() (&&)
from sqlalchemy.sql import func

from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Problem(Base):
    __tablename__ = "problems"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    difficulty = Column(String, nullable=False)
    topics = Column(ARRAY(String), nullable=False)
    constraints = Column(Text)
    test_cases = Column(JSON, nullable=False)
    expected_complexity = Column(String)
    # How to call the candidate's code: kind (function/design/codec), names, param types.
    # See executor/signature.py. Nullable so problems without one can still be discussed.
    signature = Column(JSON, nullable=True)
    # Three progressive hints (nudge → approach → algorithm outline). Never sent to the
    # browser except one at a time through the Hint agent.
    hints = Column(JSON, nullable=True)


class Interview(Base):
    __tablename__ = "interviews"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False)
    start_time = Column(DateTime(timezone=True), server_default=func.now())
    end_time = Column(DateTime(timezone=True), nullable=True)
    duration = Column(Integer)
    language = Column(String, nullable=False)
    difficulty = Column(String, nullable=False)
    topics = Column(ARRAY(String), nullable=True, default=list)
    status = Column(String, default="in_progress")


class InterviewQuestion(Base):
    """One row per problem asked in an interview, in order. Written by the question generator."""
    __tablename__ = "interview_questions"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False)
    position = Column(Integer, nullable=False)  # 1 = first question of the interview
    asked_at = Column(DateTime(timezone=True), server_default=func.now())
    solved = Column(Boolean, nullable=False, default=False)  # set when a submit is accepted
    # Phase 4
    hints_used = Column(Integer, nullable=False, default=0)
    finished_at = Column(DateTime(timezone=True), nullable=True)  # moved on / interview ended
    score = Column(Float, nullable=True)            # 0-100, frozen at finished_at
    score_breakdown = Column(JSON, nullable=True)   # components + the stats they came from


class Submission(Base):
    """Every Run and Submit, with the judge's structured result. Phase 4 scoring reads this."""
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False)
    interview_question_id = Column(Integer, ForeignKey("interview_questions.id"), nullable=True)
    kind = Column(String, nullable=False)        # "run" (sample tests) | "submit" (all tests)
    language = Column(String, nullable=False)
    code = Column(Text, nullable=False)
    status = Column(String, nullable=False)      # accepted | wrong_answer | compile_error | ...
    passed = Column(Integer, nullable=False)
    total = Column(Integer, nullable=False)
    runtime_ms = Column(Float, nullable=True)
    memory_kb = Column(Integer, nullable=True)
    result = Column(JSON, nullable=False)        # full EvaluationResult (per-test detail)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


EMBEDDING_DIM = 768  # gemini-embedding-001 truncated to 768 (Matryoshka); keeps the HNSW index small


class KnowledgeDoc(Base):
    """
    Phase 5 RAG: one interview concept / pattern / pitfall note from knowledge_base.json,
    with its embedding. Written only by `python -m rag.index`.
    """
    __tablename__ = "knowledge_docs"

    id = Column(String, primary_key=True)          # slug, e.g. "binary-search-invariants"
    title = Column(String, nullable=False)
    kind = Column(String, nullable=False)          # pattern | concept | pitfall
    topics = Column(ARRAY(String), nullable=False, default=list)
    body = Column(Text, nullable=False)
    follow_ups = Column(JSON, nullable=False)      # questions the interviewer can adapt
    content_hash = Column(String, nullable=False)  # re-embed only when the text changes
    embedding = Column(Vector(EMBEDDING_DIM), nullable=True)
