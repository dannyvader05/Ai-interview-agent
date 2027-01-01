# AI Coding Interview Agent

A full-stack, agentic AI platform that conducts realistic technical coding interviews — an AI interviewer that presents problems, discusses approach, evaluates submitted code via sandboxed execution, gives progressive hints, adapts difficulty based on performance, and generates a final interview report.

Built as a production-style agentic AI application (multi-agent orchestration, RAG, adaptive logic), not a simple chatbot wrapper — see [Design Principles](#design-principles) below.

> 🚧 **Status: In active development.** Phases 0–5.5 and 7 complete: LangGraph interviewer, Monaco editor, sandboxed code execution in Python / C++ / Java, progressive hints, deterministic scoring with per-topic reports, adaptive difficulty, RAG-driven follow-up questions (pgvector), long-term candidate memory, a voice mode (talk to the interviewer, hear its replies), and an MCP server exposing the platform's tools to any MCP client. Next: Phase 6 (streaming, tracing, deployment).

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
| Frontend | React (Vite), Tailwind CSS |
| Backend | FastAPI |
| Agent orchestration | LangGraph, LangChain |
| LLM | Google Gemini (default `gemini-3.8-flash`, set `GEMINI_MODEL` to change) via `langchain-google-genai` |
| Database | PostgreSQL 16 + SQLAlchemy (`pgvector/pgvector:pg16` image) |
| Sandbox | Docker container per run (no network, capped memory/CPU, read-only FS, non-root) |
| Code editor | Monaco Editor (`@monaco-editor/react`) |
| Voice | Web Speech API in the browser (SpeechRecognition + speechSynthesis) |
| Vector search | pgvector (HNSW, cosine) + Gemini embeddings (`gemini-embedding-001`, 768-d) |
| Tool protocol | MCP server (official `mcp` Python SDK, stdio) |
| Observability (planned) | LangSmith / Langfuse |

---

## Project Structure

```
ai-interview-agent/
├── backend/
│   ├── agent/                # LangGraph: state, nodes (router, question generator,
│   │                         #   interviewer, code evaluator), graph
│   ├── executor/             # Code executor tool: drivers per language, Docker sandbox, judge
│   ├── scoring/              # Performance Evaluator + Difficulty Manager (pure Python, no LLM)
│   ├── rag/                  # Embeddings, knowledge indexer, retriever tool
│   ├── knowledge_base.json   # 33 interview concept / pattern / pitfall notes with follow-up questions
│   ├── memory.py             # Long-term candidate memory (SQL over past interviews)
│   ├── tests/                # Executor + scoring tests, reference solutions
│   ├── problem_bank.py       # Problem DB tool (pick, record, public view)
│   ├── hints.py              # Hint agent: 3 progressive pre-written hints per problem
│   ├── database.py           # SQLAlchemy engine/session setup
│   ├── models.py             # User, Problem, Interview, InterviewQuestion, Submission
│   ├── migrate.py            # Idempotent dev migrations
│   ├── seed_data.json        # 15 problems: signatures, sample + hidden tests, hints
│   ├── seed_db.py            # Upserts seed_data.json into the DB
│   ├── main.py               # FastAPI app and routes
│   ├── mcp_server.py         # MCP server: problem bank, judge, retriever, memory as tools
│   └── .env                  # DATABASE_URL, GOOGLE_API_KEY (not committed)
├── frontend/src/
│   ├── api.js                # Fetch wrappers for backend endpoints
│   ├── InterviewSetup.jsx    # Interview configuration form
│   ├── InterviewRoom.jsx     # Interview state + split layout
│   ├── ChatPanel.jsx, ProblemPanel.jsx, CodeEditor.jsx, ResultsPanel.jsx
│   ├── ReportView.jsx        # Final report: overall, per-topic, per-question scores
│   ├── ProfileCard.jsx       # "Your history": weak/strong topics, common mistakes
│   ├── speech.js             # Voice mode: speech-to-text / text-to-speech hooks
│   └── App.jsx
├── .mcp.json                 # Registers the MCP server with Claude Code
└── docker-compose.yml        # PostgreSQL + pgvector container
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
# Optional: GEMINI_MODEL=gemini-2.5-flash   (default gemini-3.8-flash)
```

Start Postgres (from repo root):
```bash
docker compose up -d
```

Create tables, seed data, index the knowledge base, and pull the sandbox images:
```bash
cd backend
python migrate.py
python seed_db.py
python -m rag.index        # embeds knowledge_base.json into pgvector (re-run after editing it)
python -m executor.setup   # python:3.12-slim, gcc:14, eclipse-temurin:21-jdk
```

Run the tests (executor tests need Docker; the SQL stats test needs Postgres):
```bash
pip install -r requirements-dev.txt
pytest -q
```

Run the API:
```bash
uvicorn main:app --reload
```
API docs available at `http://localhost:8000/docs`.

### MCP server (optional)
The problem bank, sandboxed judge, knowledge retriever and candidate memory are also exposed as MCP tools
(`list_problems`, `get_problem`, `run_code`, `submit_code`, `search_knowledge`, `get_candidate_profile`)
plus a `mock_interview` prompt. Claude Code picks it up from `.mcp.json` (approve it when `claude` starts).
For Claude Desktop, add to `claude_desktop_config.json`:
```json
{ "mcpServers": { "interview-tools": {
    "command": "/absolute/path/to/backend/venv/bin/python",
    "args": ["/absolute/path/to/backend/mcp_server.py"] } } }
```
Postgres (and Docker, for the judge) must be running.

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
| 4 — Adaptive Difficulty | ✅ Done | Hint agent (3 levels), Performance Evaluator (per-question + per-topic scores), Difficulty Manager, final report |
| 5 — RAG + Memory | ✅ Done | pgvector knowledge base that drives probing and follow-up questions; long-term memory (weak/strong topics, solved problems, typical mistakes) |
| 5.5 — Voice mode | ✅ Done | Speak answers (speech-to-text), hear replies (text-to-speech), hands-free turn-taking; speakable replies from the agent |
| 6 — Streaming + Observability | ⏳ Planned | Token streaming, LangSmith tracing, evaluation set, deployment |
| 7 — MCP | ✅ Done | MCP server wrapping the problem bank, code judge, retriever and memory; works with Claude Code / Claude Desktop |

---

## Design Principles

- **Don't use an LLM for what deterministic code does better.** Code correctness is judged by actual sandboxed execution against test cases, not by asking the LLM whether code is right. Adaptive difficulty comes from a scoring function, not LLM judgment.
- **Multi-agent, not single-prompt.** The interview is orchestrated by distinct LangGraph nodes (Interview Manager, Question Generator, Interviewer, Evaluator, Hint Agent, Performance Evaluator) rather than one large system prompt handling everything.
- **RAG used functionally, not decoratively.** Retrieval informs follow-up question generation (e.g., a candidate solving LRU Cache prompts retrieval of relevant interview knowledge, generating a targeted follow-up) rather than existing just to say the project "uses RAG."

---

## License

Personal project — not currently licensed for reuse.
