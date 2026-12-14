from typing import Annotated, TypedDict

from langgraph.graph import add_messages


class InterviewState(TypedDict):
    interview_id: int
    messages: Annotated[list, add_messages]
    current_problem: dict | None
    asked_problem_ids: list[int]
    # stage controls what the interviewer does each turn
    # flow: intro → problem → discussion → coding → follow_up → wrap_up → end
    stage: str
    difficulty: str
    topics: list[str]
    language: str
    duration: int
    hints_used: int
    # Phase 3: code execution
    # pending_submission is set by POST /submit for exactly one graph run: it routes
    # the graph to the code_evaluator node, which clears it again.
    pending_submission: dict | None
    # last_submission is a compact summary of the latest Run/Submit, so the
    # interviewer knows where the candidate stands on later turns.
    last_submission: dict | None
