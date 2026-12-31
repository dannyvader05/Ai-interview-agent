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
    hints_used: int  # total over the whole interview
    # Phase 3: code execution
    # pending_submission is set by POST /submit for exactly one graph run: it routes
    # the graph to the code_evaluator node, which clears it again.
    pending_submission: dict | None
    # last_submission is a compact summary of the latest Run/Submit, so the
    # interviewer knows where the candidate stands on later turns.
    last_submission: dict | None
    # Phase 4
    # hints given on the current problem (0-3); reset when the next problem starts.
    problem_hints: int
    # pending_next is set by POST /next for exactly one graph run: it routes the graph
    # to the difficulty_manager node with the finished question's score.
    pending_next: dict | None
    # Phase 5
    # memory: compact long-term profile (weak/strong topics, solved problems, typical
    # mistakes) loaded once at /start from past interviews. None for a new candidate.
    memory: dict | None
    # knowledge: notes retrieved for the current problem + phase, with the cache key
    # "problem_id:phase" so retrieval runs once per phase, not on every turn.
    knowledge: dict | None
    # Phase 5.5: the latest turn came from the microphone. Set by each request, so
    # the candidate can switch between typing and talking at any time.
    voice_mode: bool
