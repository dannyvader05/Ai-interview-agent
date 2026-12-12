from sqlalchemy import Column, Integer, String, Text, DateTime, ARRAY, JSON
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