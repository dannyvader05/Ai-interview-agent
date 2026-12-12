from typing import TypedDict, Optional, Annotated
from langgraph.graph import add_messages


class InterviewState(TypedDict):
    interview_id: int
    messages: Annotated[list, add_messages]
    current_problem: Optional[dict]
    asked_problem_ids: list[int]
    # stage controls what the interviewer does each turn
    # flow: intro → problem → discussion → coding → follow_up → wrap_up → end
    stage: str
    difficulty: str
    topics: list[str]
    language: str
    duration: int
    hints_used: int
