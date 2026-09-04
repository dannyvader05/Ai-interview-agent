# AI Coding Interview Agent

A full-stack, agentic AI platform that conducts realistic technical coding interviews — an AI interviewer that presents problems, discusses approach, evaluates submitted code via sandboxed execution, gives progressive hints, adapts difficulty based on performance, and generates a final interview report.

Built as a production-style agentic AI application (multi-agent orchestration, RAG, adaptive logic), not a simple chatbot wrapper — see [Design Principles](#design-principles) below.

> 🚧 **Status: In active development.** Phases 0 and 1 complete (environment, DB, API, and frontend foundation). Currently building Phase 2 (LangGraph agent core).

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
| Local infra | Docker (Postgres now; sandboxed code execution in Phase 3) |
| Vector DB (planned) | pgvector / Chroma |
| Code editor (planned) | Monaco Editor |
| Observability (planned) | LangSmith / Langfuse |

---

## Project Structure

```
ai-interview-agent/
├── backend/
│   ├── database.py       # SQLAlchemy engine/session setup
│   ├── models.py         # User, Problem, Interview tables
│   ├── init_db.py        # One-time table creation script
│   ├── seed_data.json    # 15 starter coding problems
│   ├── seed_db.py        # Loads seed_data.json into the DB
│   ├── main.py           # FastAPI app and routes
│   ├── requirements.txt
│   └── .env              # DATABASE_URL, GOOGLE_API_KEY (not committed)
├── frontend/
│   └── src/
│       ├── api.js             # Fetch wrapper for backend endpoints
│       ├── InterviewSetup.jsx # Interview configuration form
│       └── App.jsx
├── docker-compose.yml    # PostgreSQL container
└── .gitignore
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

Create tables and seed data:
```bash
cd backend
python init_db.py
python seed_db.py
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
| 2 — Agentic Core | 🔨 In progress | LangGraph: Interview Manager, Question Generator, Interviewer Agent |
| 3 — Code Editor + Execution | ⏳ Planned | Monaco editor, sandboxed code execution, test evaluation |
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
