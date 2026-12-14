from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from .nodes import make_code_evaluator, make_interviewer, make_question_generator, make_stage_router
from .state import InterviewState

# Single in-process checkpointer: survives requests, lost on server restart.
# Swap for langgraph-checkpoint-postgres to persist interviews across restarts.
_checkpointer = InMemorySaver()


def route_entry(state: InterviewState) -> str:
    """
    Conditional entry: a code submission goes straight to the Code Evaluation agent.
    A normal chat message goes through stage routing as before.
    """
    return "code_evaluator" if state.get("pending_submission") else "stage_router"


def route_after_stage_router(state: InterviewState) -> str:
    """
    Conditional edge: after the stage router runs, decide which node is next.
    If we just entered 'problem' and have no problem loaded yet → fetch one.
    Everything else goes straight to the interviewer.
    """
    stage = state["stage"]
    needs_problem = stage == "problem" and state.get("current_problem") is None
    return "question_generator" if needs_problem else "interviewer"


def build_graph(llm, db_session_factory):
    """
    Builds and compiles the interview state machine.
    Call once at app startup; the returned graph is a singleton.

    Graph topology:
        START ─(submission?)─► code_evaluator → END
          └─(chat message)─► stage_router ─(needs problem?)─► question_generator → interviewer → END
                                         └─(no)────────────────────────────────► interviewer → END
    """
    builder = StateGraph(InterviewState)

    builder.add_node("stage_router", make_stage_router(llm))
    builder.add_node("question_generator", make_question_generator(db_session_factory))
    builder.add_node("interviewer", make_interviewer(llm))
    builder.add_node("code_evaluator", make_code_evaluator(llm))

    builder.add_conditional_edges(
        START,
        route_entry,
        {"code_evaluator": "code_evaluator", "stage_router": "stage_router"},
    )
    builder.add_conditional_edges(
        "stage_router",
        route_after_stage_router,
        {"question_generator": "question_generator", "interviewer": "interviewer"},
    )
    builder.add_edge("question_generator", "interviewer")
    builder.add_edge("interviewer", END)
    builder.add_edge("code_evaluator", END)

    return builder.compile(checkpointer=_checkpointer)
