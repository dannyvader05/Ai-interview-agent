# AI Coding Interview Agent

A full-stack, agentic AI platform that conducts realistic technical coding interviews — an AI interviewer that presents problems, discusses approach, evaluates submitted code via sandboxed execution, gives progressive hints, adapts difficulty based on performance, and generates a final interview report.

Built as a production-style agentic AI application (multi-agent orchestration, RAG, adaptive logic), not a simple chatbot wrapper — see [Design Principles](#design-principles) below.

> 🚧 **Status: In active development.** Phases 0–3 complete: LangGraph interviewer, Monaco editor, and sandboxed code execution in Python / C++ / Java. Next: Phase 4 (hints + adaptive difficulty).

---

## What it does

A candidate selects a topic, difficulty, duration, and language, then goes through a full interview:
1. Reads the problem statement
2. Discusses their approach with an AI interviewer
3. Writes code in an in-browser editor
4. Runs it against test cases
5. Receives hints if requested
6. Answers follow-up questions on complexity and design
7. Gets a detailed performance report at the end

---

## Tech Stack

| Layer | Tech |
|---|---|
| Frontend | React (Vite), Tailwind CSS — no TypeScript |
| Backend | FastAPI |
| Agent orchestration | LangGraph, LangChain |
| LLM | Google Gemini (`gemini-3.6-flash`) via `langchain-google-genai` |
| Database | PostgreSQL + SQLAlchemy |
| Sandbox | Docker container per run (no network, capped memory/CPU, read-only FS, non-root) |
| Code editor | Monaco Editor (`@monaco-editor/react`) |
| Vector DB (planned) | pgvector / Chroma |
| Observability (planned) | LangSmith / Langfuse |

---

## Project Structure

```
ai-interview-agent/
├── backend/
│   ├── agent/                # LangGraph: state, nodes (router, question generator,
│   │                         #   interviewer, code evaluator), graph
│   ├── executor/             # Code executor tool: drivers per language, Docker sandbox, judge
│   ├── tests/                # Executor tests + reference solutions
│   ├── problem_bank.py       # Problem DB tool (pick, record, public view)
│   ├── database.py           # SQLAlchemy engine/session setup
│   ├── models.py             # User, Problem, Interview, InterviewQuestion, Submission
│   ├── migrate.py            # Idempotent dev migrations
│   ├── seed_data.json        # 15 problems with signatures + sample and hidden tests
│   ├── seed_db.py            # Upserts seed_data.json into the DB
│   ├── main.py               # FastAPI app and routes
│   └── .env                  # DATABASE_URL, GOOGLE_API_KEY (not committed)
├── frontend/src/
│   ├── api.js                # Fetch wrappers for backend endpoints
│   ├── InterviewSetup.jsx    # Interview configuration form
│   ├── InterviewRoom.jsx     # Interview state + split layout
│   ├── ChatPanel.jsx, ProblemPanel.jsx, CodeEditor.jsx, ResultsPanel.jsx
│   └── App.jsx
└── docker-compose.yml        # PostgreSQL container
```

---

## Getting Started

### Prerequisites
- Python 3.10+
- Node.js + npm
- Docker Desktop

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`:
```
DATABASE_URL=postgresql://interview_admin:devpassword@localhost:5432/interview_agent
GOOGLE_API_KEY=your_gemini_api_key_here
```

Start Postgres (from repo root):
```bash
docker compose up -d
```

Create tables, seed data, and pull the sandbox images:
```bash
cd backend
python migrate.py
python seed_db.py
python -m executor.setup   # python:3.12-slim, gcc:14, eclipse-temurin:21-jdk
```

Run the executor tests (Docker must be running):
```bash
pip install -r requirements-dev.txt
pytest -q
```

Run the API:
```bash
uvicorn main:app --reload
```
API docs available at `http://localhost:8000/docs`.

### Frontend
```bash
cd frontend
npm install
npm run dev
```
App available at `http://localhost:5173`.

---

## Roadmap

| Phase | Status | Description |
|---|---|---|
| 0 — Environment Setup | ✅ Done | Repo structure, Docker Postgres, Vite + Tailwind frontend |
| 1 — Foundation | ✅ Done | DB schema, seed data, FastAPI routes, React interview setup flow |
| 2 — Agentic Core | ✅ Done | LangGraph: Interview Manager, Question Generator, Interviewer Agent |
| 3 — Code Editor + Execution | ✅ Done | Monaco editor, Docker sandbox (Python/C++/Java), deterministic judge, Code Evaluation agent |
| 4 — Adaptive Difficulty | ⏳ Planned | Hint agent, performance scoring, difficulty adjustment |
| 5 — RAG + Memory | ⏳ Planned | Vector DB of interview concepts, long-term candidate memory |
| 6 — Streaming + Observability | ⏳ Planned | Token streaming, LangSmith tracing, evaluation set, deployment |
| 7 — MCP (stretch) | ⏳ Deferred | Expose tools via MCP |

---

## Design Principles

- **Don't use an LLM for what deterministic code does better.** Code correctness is judged by actual sandboxed execution against test cases, not by asking the LLM whether code is right. Adaptive difficulty comes from a scoring function, not LLM judgment.
- **Multi-agent, not single-prompt.** The interview is orchestrated by distinct LangGraph nodes (Interview Manager, Question Generator, Interviewer, Evaluator, Hint Agent, Performance Evaluator) rather than one large system prompt handling everything.
- **RAG used functionally, not decoratively.** Retrieval informs follow-up question generation (e.g., a candidate solving LRU Cache prompts retrieval of relevant interview knowledge, generating a targeted follow-up) rather than existing just to say the project "uses RAG."

---

## License

Personal project — not currently licensed for reuse.
