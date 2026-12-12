from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver
from .state import InterviewState
from .nodes import make_stage_router, make_question_generator, make_interviewer

# Single in-process checkpointer — survives requests, lost on server restart.
# Phase 2 uses this; Phase 3+ will swap in langgraph-checkpoint-postgres.
_checkpointer = InMemorySaver()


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
        START → stage_router ──(needs problem?)──► question_generator → interviewer → END
                             └──(no)─────────────────────────────────► interviewer → END
    """
    stage_router = make_stage_router(llm)
    question_generator = make_question_generator(db_session_factory)
    interviewer = make_interviewer(llm)

    builder = StateGraph(InterviewState)

    builder.add_node("stage_router", stage_router)
    builder.add_node("question_generator", question_generator)
    builder.add_node("interviewer", interviewer)

    builder.set_entry_point("stage_router")

    builder.add_conditional_edges(
        "stage_router",
        route_after_stage_router,
        {
            "question_generator": "question_generator",
            "interviewer": "interviewer",
        },
    )

    builder.add_edge("question_generator", "interviewer")
    builder.add_edge("interviewer", END)

    return builder.compile(checkpointer=_checkpointer)
