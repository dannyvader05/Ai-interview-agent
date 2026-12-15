from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from scoring import next_difficulty

from .state import InterviewState
from .submission_report import as_message, compact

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
- coding → follow_up: the candidate's code has been accepted by the test runner, or coding is clearly finished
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
    Picks a problem from the DB deterministically (no LLM) via the problem bank,
    and records it in interview_questions.
    """
    def question_generator(state: InterviewState) -> dict:
        import problem_bank  # local import avoids circular deps at module load

        db = db_session_factory()
        try:
            problem = problem_bank.pick_problem(
                db, state["difficulty"], state["topics"], state["asked_problem_ids"]
            )
            if problem is None:
                # Every problem has been asked: nothing left to present, so wrap up.
                return {"stage": "wrap_up"}

            problem_bank.record_question(db, state["interview_id"], problem.id)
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

        last = state.get("last_submission")
        code_section = "\nLatest code result: none yet."
        if last:
            code_section = (
                f"\nLatest code result: {last['kind']} in {last['language']}: "
                f"{last['status']}, {last['passed']}/{last['total']} tests passed."
            )

        system = f"""You are a friendly but rigorous technical interviewer at a top tech company.

Interview settings:
- Language: {state['language']}
- Difficulty: {state['difficulty']}
- Duration: {state['duration']} minutes
- Hints used on this problem: {state.get('problem_hints', 0)} of 3
{problem_section}
Current stage: {stage}

The candidate has a code editor next to this chat. "Run" checks their code against the
sample tests; "Submit" runs all tests, including hidden ones. Whether code is correct is
decided ONLY by that test runner, never by you: don't call their code right or wrong
beyond what the latest result says.{code_section}

There is also a "Hint" button: it gives pre-written hints (they appear in this chat as
"Hint k/3") and each one lowers the candidate's score. If they're stuck, you may suggest
it, but never give away more than the hints already shown.

How to behave at each stage:
- intro: Welcome the candidate warmly. Ask them to briefly introduce themselves and their coding background. Keep it conversational.
- problem: Present the active problem clearly (the full statement and examples are also shown in a panel beside the chat). Ask what their initial approach would be. Do NOT show any solution or pseudocode.
- discussion: Probe deeper — ask about edge cases, time/space complexity, and alternative approaches. Push them to think harder.
- coding: Ask them to write the code in the editor and Run / Submit it. Ask clarifying questions. If they're stuck ask a guiding question — do NOT write the code for them.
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


def stage_after_submission(stage: str, status: str) -> str:
    """
    Deterministic stage update after a Submit: accepted code moves the interview to
    follow-up; anything else means we're (at least) in coding. Never moves backwards.
    """
    target = "follow_up" if status == "accepted" else "coding"
    return target if STAGE_ORDER.index(target) > STAGE_ORDER.index(stage) else stage


def make_code_evaluator(llm):
    """
    The Code Evaluation agent. It receives a verdict already decided by the judge
    (sandboxed execution against test cases) and explains it like an interviewer
    would. It does NOT decide correctness and never writes the fix.
    """
    def code_evaluator(state: InterviewState) -> dict:
        report = state["pending_submission"]
        stage = stage_after_submission(state["stage"], report["status"])
        problem = state.get("current_problem") or {}

        system = f"""You are the technical interviewer, reacting to the candidate's code submission.

Problem: {problem.get('title', 'unknown')}
Expected complexity (for your reference only, don't state it): {problem.get('expected_complexity', 'N/A')}

The message below contains the candidate's code and the judge's verdict. The verdict comes
from actually running the code against test cases. It is FINAL: never contradict it, and
never claim code works or fails beyond what it says.

How to respond, based on the verdict:
- accepted: Acknowledge briefly. Then ask them to state the time and space complexity of
  their code, or ask one follow-up about an optimization or trade-off.
- wrong_answer: Say which test failed. For a visible test you may cite the input, expected
  and actual output. For a HIDDEN test, never quote its values; describe the kind of case
  instead (e.g. "an input with duplicates"). Ask one guiding question that leads them to
  the bug.
- runtime_error / time_limit_exceeded / memory_limit_exceeded: Explain what that verdict
  usually means for code like theirs (e.g. index out of range, infinite loop, too-slow
  algorithm for the constraints) and ask a guiding question.
- compile_error: Point them at the compiler message and the line it names.
- internal_error: Say the test runner had a problem and ask them to try again.

ABSOLUTE RULES:
1. NEVER write corrected code or the solution, not even a snippet.
2. Be concise (2-5 sentences) and ask at most one question.
3. Talk to the candidate directly, like a human interviewer."""

        submission = HumanMessage(content=as_message(report))
        response = llm.invoke([SystemMessage(content=system)] + state["messages"] + [submission])
        return {
            "messages": [submission, response],
            "stage": stage,
            "pending_submission": None,
            "last_submission": compact(report),
        }

    return code_evaluator


def make_difficulty_manager():
    """
    Runs when the candidate moves on to the next problem (POST /next). Pure Python:
    the finished question's score goes through the Difficulty Manager's scoring
    function, then the state is reset for a fresh problem. The graph continues to
    question_generator, which picks a problem at the new difficulty.
    """
    def difficulty_manager(state: InterviewState) -> dict:
        finished = state["pending_next"]
        old = state["difficulty"]
        new, reason = next_difficulty(old, finished["score"], finished["hints_used"])
        note = HumanMessage(content=(
            f"[The candidate moved on from {finished['title']}. Its score was {finished['score']:g}/100, "
            f"so the Difficulty Manager set the next problem to {new} ({reason}). "
            f"Present the new problem.]"
        ))
        return {
            "messages": [note],
            "difficulty": new,
            "stage": "problem",          # deliberate jump back: a new problem starts the cycle again
            "current_problem": None,     # makes question_generator fetch the next one
            "problem_hints": 0,
            "last_submission": None,
            "pending_next": None,
        }

    return difficulty_manager
