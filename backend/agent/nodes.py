from typing import Literal
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage
from .state import InterviewState

STAGE_ORDER = ["intro", "problem", "discussion", "coding", "follow_up", "wrap_up", "end"]


# --- Structured output model for stage routing ---

class StageDecision(BaseModel):
    stage: Literal["intro", "problem", "discussion", "coding", "follow_up", "wrap_up", "end"] = Field(
        description="The stage the interview should be in after this message"
    )


# --- Node factories (closures so nodes stay pure functions) ---

def make_stage_router(llm):
    """
    Decides whether to advance the interview stage.
    Uses structured output so we get a guaranteed valid stage back — no string parsing.
    """
    routing_llm = llm.with_structured_output(StageDecision)

    def stage_router(state: InterviewState) -> dict:
        current = state["stage"]
        if current == "end":
            return {}  # terminal — nothing to update

        system = f"""You are managing a technical coding interview's progression.

Current stage: {current}
Stage order: {" → ".join(STAGE_ORDER)}

Rules for advancing:
- intro → problem: candidate has introduced themselves (1-2 exchanges done)
- problem → discussion: interviewer has presented the problem and candidate has responded with an initial approach
- discussion → coding: candidate has discussed approach, edge cases, and complexity clearly
- coding → follow_up: main coding discussion is complete
- follow_up → wrap_up: follow-up questions are exhausted or time is nearly up
- wrap_up → end: wrap-up message has been sent
- NEVER skip a stage. NEVER go backwards.
- When in doubt, stay on the current stage.

Look at the conversation and return the correct stage."""

        result = routing_llm.invoke([SystemMessage(content=system)] + state["messages"])
        return {"stage": result.stage}

    return stage_router


def make_question_generator(db_session_factory):
    """
    Picks a problem from the DB deterministically — no LLM.
    Filters by difficulty and topic overlap, excludes already-asked problems.
    """
    def question_generator(state: InterviewState) -> dict:
        from models import Problem  # local import avoids circular deps at module load

        db = db_session_factory()
        try:
            query = db.query(Problem).filter(Problem.difficulty == state["difficulty"])

            if state["topics"]:
                query = query.filter(Problem.topics.overlap(state["topics"]))

            if state["asked_problem_ids"]:
                query = query.filter(Problem.id.notin_(state["asked_problem_ids"]))

            problem = query.first()

            # Fallback: ignore topic filter if nothing matched
            if problem is None:
                query = db.query(Problem).filter(Problem.difficulty == state["difficulty"])
                if state["asked_problem_ids"]:
                    query = query.filter(Problem.id.notin_(state["asked_problem_ids"]))
                problem = query.first()

            if problem is None:
                return {}  # ran out of problems

            return {
                "current_problem": {
                    "id": problem.id,
                    "title": problem.title,
                    "description": problem.description,
                    "difficulty": problem.difficulty,
                    "topics": problem.topics,
                    "constraints": problem.constraints,
                    "expected_complexity": problem.expected_complexity,
                },
                "asked_problem_ids": state["asked_problem_ids"] + [problem.id],
            }
        finally:
            db.close()

    return question_generator


def make_interviewer(llm):
    """
    The core interviewer LLM node.
    Receives the full state so it knows the stage, problem, language, etc.
    Never reveals the solution — that is a hard rule in the system prompt.
    """
    def interviewer(state: InterviewState) -> dict:
        stage = state["stage"]
        problem = state.get("current_problem")

        problem_section = ""
        if problem:
            problem_section = f"""
---
Active Problem: {problem['title']} ({problem['difficulty']})
Description: {problem['description']}
Constraints: {problem.get('constraints', 'N/A')}
Expected complexity: {problem.get('expected_complexity', 'N/A')}
Topics: {', '.join(problem.get('topics', []))}
---"""

        system = f"""You are a friendly but rigorous technical interviewer at a top tech company.

Interview settings:
- Language: {state['language']}
- Difficulty: {state['difficulty']}
- Duration: {state['duration']} minutes
- Hints used so far: {state['hints_used']}
{problem_section}
Current stage: {stage}

How to behave at each stage:
- intro: Welcome the candidate warmly. Ask them to briefly introduce themselves and their coding background. Keep it conversational.
- problem: Present the active problem clearly. Ask what their initial approach would be. Do NOT show any solution or pseudocode.
- discussion: Probe deeper — ask about edge cases, time/space complexity, and alternative approaches. Push them to think harder.
- coding: Encourage them to write code. Ask clarifying questions. If they're stuck ask a guiding question — do NOT write the code for them.
- follow_up: Ask follow-up questions about optimizations, tradeoffs, or related variations of the problem.
- wrap_up: Briefly summarize what went well. Give one concrete improvement tip. Keep it positive and constructive.
- end: Thank the candidate and close the session.

ABSOLUTE RULES:
1. NEVER reveal the solution or write the full solution code.
2. NEVER skip the current stage's purpose.
3. Act like a real human interviewer — be concise, ask one question at a time."""

        response = llm.invoke([SystemMessage(content=system)] + state["messages"])
        return {"messages": [response]}

    return interviewer
