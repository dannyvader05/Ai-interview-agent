# Phase 2 — LangGraph Agentic Core

## What was built

Replaced the single-turn `/chat` stub with a real multi-turn LangGraph state machine. The interview now has persistent state across HTTP requests, stage-aware behaviour, and a proper chat UI.

## New files

| File | Purpose |
|---|---|
| `backend/agent/__init__.py` | Makes `agent/` a Python package |
| `backend/agent/state.py` | `InterviewState` TypedDict — the single source of truth for a live interview |
| `backend/agent/nodes.py` | Three node factories: `make_stage_router`, `make_question_generator`, `make_interviewer` |
| `backend/agent/graph.py` | Assembles and compiles the LangGraph `StateGraph`; exposes `build_graph()` |
| `backend/migrate.py` | One-off SQL migration to add `topics VARCHAR[]` to the `interviews` table |
| `frontend/src/InterviewChat.jsx` | Chat UI: message bubbles, stage badge, loading state, auto-scroll |

## Changed files

| File | Change |
|---|---|
| `backend/models.py` | Added `topics = Column(ARRAY(String))` to `Interview` |
| `backend/main.py` | Replaced `/chat` with `POST /interviews/{id}/start` and `POST /interviews/{id}/message`; `POST /interviews` now takes a JSON body with topics |
| `frontend/src/App.jsx` | Routes between setup and chat via `interview` state |
| `frontend/src/InterviewSetup.jsx` | Added topic chip selector; calls `onStart(interview)` instead of rendering raw JSON |
| `frontend/src/api.js` | Replaced `sendChatMessage`; added `startInterview` and `sendMessage`; `createInterview` now sends JSON body |

## Graph topology

```
START → stage_router ──(needs problem?)──► question_generator → interviewer → END
                     └──(no)─────────────────────────────────► interviewer → END
```

- `stage_router` — LLM with structured output (`StageDecision` Pydantic model). Returns the current or advanced stage as one of 7 valid values.
- `question_generator` — Pure deterministic DB query. Filters by difficulty, topic overlap (PostgreSQL `&&` operator), excludes already-asked problem IDs. No LLM.
- `interviewer` — LLM with a stage-aware system prompt. Knows the active problem, language, difficulty, hints used. Hardcoded rule: never reveal the solution.

## State schema

```python
class InterviewState(TypedDict):
    interview_id: int
    messages: Annotated[list, add_messages]  # reducer accumulates messages across invocations
    current_problem: Optional[dict]
    asked_problem_ids: list[int]
    stage: str           # intro | problem | discussion | coding | follow_up | wrap_up | end
    difficulty: str
    topics: list[str]
    language: str
    duration: int
    hints_used: int
```

## Key decisions

**`add_messages` reducer** — LangGraph's built-in reducer that appends new messages to the existing list rather than replacing it. This is what makes multi-turn conversations work: each `graph.invoke()` call gets `{"messages": [new_human_message]}` and the reducer merges it with the full history stored in the checkpointer.

**`InMemorySaver` for now** — State is stored in-process. Fast for dev, lost on server restart. Phase 3+ will swap in `langgraph-checkpoint-postgres` which persists to the same Docker Postgres we already have.

**One thread_id per interview** — `config = {"configurable": {"thread_id": str(interview_id)}}`. Every `graph.invoke()` call with the same thread_id automatically loads and saves state via the checkpointer.

**Structured output for routing** — `llm.with_structured_output(StageDecision)` forces the LLM to return a valid stage string inside a Pydantic model. If we parsed prose instead, we'd get hallucinated or misspelled stage names.

**Node factories (closures)** — `make_question_generator(db_session_factory)` returns a function that closes over `SessionLocal`. This lets the node manage its own DB session without FastAPI's DI, since nodes run inside the graph (not inside an HTTP request).

**`/start` endpoint** — Seeds the initial state (interview settings from DB) and runs the graph with a `[START]` trigger so the interviewer says hello before the candidate types anything.

## Issues hit

- Two venvs (`backend/venv` vs repo-root `.venv`). The backend venv (`backend/venv`) is the active one for running nodes. Keep one and update `.gitignore`.
- Gemini model names: `gemini-2.0-flash` was deprecated. Using `gemini-2.0-flash` (verify via API error message if it fails again).
- `Base.metadata.create_all()` doesn't ALTER existing tables — needed `migrate.py` to add the topics column to an already-created `interviews` table.

## How to run

```bash
# 1. Start Postgres
docker compose up -d

# 2. Run migration (adds topics column — only needed once)
cd backend && python migrate.py

# 3. Start backend
uvicorn main:app --reload

# 4. Start frontend
cd frontend && npm run dev
```

Then open http://localhost:5173, pick your settings and topics, click Start Interview.
