from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from .nodes import (
    make_code_evaluator,
    make_difficulty_manager,
    make_interviewer,
    make_knowledge_retriever,
    make_question_generator,
    make_stage_router,
)
from .state import InterviewState

# Stages that only make sense with a problem on the table (wrap_up/end can run without one,
# e.g. after the question bank ran out).
PROBLEM_STAGES = ("problem", "discussion", "coding", "follow_up")

# Single in-process checkpointer: survives requests, lost on server restart.
# Swap for langgraph-checkpoint-postgres to persist interviews across restarts.
_checkpointer = InMemorySaver()


def route_entry(state: InterviewState) -> str:
    """
    Conditional entry, decided by which one-shot field the route set:
    a code submission goes straight to the Code Evaluation agent, "next problem"
    goes to the Difficulty Manager, a normal chat message goes through stage routing.
    """
    if state.get("pending_submission"):
        return "code_evaluator"
    if state.get("pending_next"):
        return "difficulty_manager"
    return "stage_router"


def route_after_stage_router(state: InterviewState) -> str:
    """
    Conditional edge: after the stage router runs, decide which node is next.
    Any stage from 'problem' on needs a problem: if none is loaded yet → fetch one.
    Everything else goes to the knowledge retriever (a no-op when nothing is needed).
    """
    stage = state["stage"]
    needs_problem = stage in PROBLEM_STAGES and state.get("current_problem") is None
    return "question_generator" if needs_problem else "knowledge_retriever"


def build_graph(llm, db_session_factory):
    """
    Builds and compiles the interview state machine.
    Call once at app startup; the returned graph is a singleton.

    Graph topology:
        START ─(submission?)─► code_evaluator → END
          ├─(next problem?)─► difficulty_manager → question_generator → knowledge_retriever → interviewer → END
          └─(chat message)──► stage_router ─(needs problem?)─► question_generator → knowledge_retriever → interviewer → END
                                          └─(no)────────────────────────────────► knowledge_retriever → interviewer → END
    """
    builder = StateGraph(InterviewState)

    builder.add_node("stage_router", make_stage_router(llm))
    builder.add_node("question_generator", make_question_generator(db_session_factory))
    builder.add_node("interviewer", make_interviewer(llm))
    builder.add_node("code_evaluator", make_code_evaluator(llm))
    builder.add_node("difficulty_manager", make_difficulty_manager())
    builder.add_node("knowledge_retriever", make_knowledge_retriever(db_session_factory))

    builder.add_conditional_edges(
        START,
        route_entry,
        {
            "code_evaluator": "code_evaluator",
            "difficulty_manager": "difficulty_manager",
            "stage_router": "stage_router",
        },
    )
    builder.add_conditional_edges(
        "stage_router",
        route_after_stage_router,
        {"question_generator": "question_generator", "knowledge_retriever": "knowledge_retriever"},
    )
    builder.add_edge("difficulty_manager", "question_generator")
    builder.add_edge("question_generator", "knowledge_retriever")
    builder.add_edge("knowledge_retriever", "interviewer")
    builder.add_edge("interviewer", END)
    builder.add_edge("code_evaluator", END)

    return builder.compile(checkpointer=_checkpointer)
