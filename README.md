# AI Coding Interview Agent

An AI interviewer for practicing coding interviews. You pick a topic, difficulty and language, and it runs the interview: gives you a problem, talks through your approach, runs your code against test cases, gives hints if you're stuck, asks follow-up questions and gives you a report at the end.

**Status:** All phases (0 to 7) are done.

## Features

- Interview flow built with LangGraph (separate nodes for routing, picking questions, interviewing, evaluating code)
- Code runs in a Docker sandbox (Python, C++, Java) against sample and hidden tests
- Pass/fail and scores are computed in code, not by the LLM
- 3 hints per problem; using them lowers your score
- Difficulty goes up or down based on how you did on the last problem
- Follow-up questions use RAG over a small set of interview notes (pgvector)
- Remembers your weak and strong topics across interviews
- Voice mode: talk to the interviewer and hear its replies
- MCP server so Claude Code / Claude Desktop can use the problem bank and judge
- Interviewer replies stream token by token (SSE)
- Interview state is saved in Postgres, so it survives server restarts
- Eval set that checks the AI's behavior on cases taken from real failures
- Optional LangSmith tracing of every agent run

## Tech Stack

- **Frontend:** React (Vite), Tailwind, Monaco editor
- **Backend:** FastAPI
- **AI:** LangGraph, LangChain, Google Gemini
- **Database:** PostgreSQL + pgvector, SQLAlchemy
- **Sandbox:** Docker
- **Other:** Web Speech API (voice), MCP Python SDK, pytest, Ruff

## Project Structure

```
backend/
  agent/           LangGraph state, nodes and graph
  executor/        runs code in Docker and checks the output
  scoring/         scoring, difficulty changes, final report
  rag/             embeddings, indexing, retrieval
  tests/
  main.py          FastAPI routes
  mcp_server.py    MCP server
  problem_bank.py  picks problems from the DB
  hints.py         hints
  memory.py        candidate history from past interviews
  models.py        database tables
  seed_data.json   15 problems
frontend/src/      React components, api.js, speech.js
  evals/           eval cases and checks for the AI (python -m evals.run)
  Dockerfile       backend image for deployment
deploy/Caddyfile   HTTPS reverse proxy
docker-compose.yml Postgres container
docker-compose.prod.yml  production: db + api + Caddy
```

## Running Locally

You need Python 3.10+, Node.js and Docker Desktop.

**1. Database**
```bash
docker compose up -d
```

**2. Backend**
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Copy `backend/.env.example` to `backend/.env` and add your `GOOGLE_API_KEY`.

First time only:
```bash
python migrate.py
python seed_db.py
python -m rag.index
python -m executor.setup
```

Start the server:
```bash
uvicorn main:app --reload
```
API docs: http://localhost:8000/docs

**3. Frontend**
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

**Tests:** `pip install -r requirements-dev.txt && pytest -q` (Docker and Postgres need to be running)

**Evals (optional):** `python -m evals.run --repeat 3` runs the eval cases against the real LLM.

**Deploy:** backend with `docker compose -f docker-compose.prod.yml up -d` on a VM (the judge needs Docker, so hosts like Render won't work), frontend on Vercel with `VITE_API_URL` set.

**MCP (optional):** Claude Code picks up the server from `.mcp.json`. For Claude Desktop, add `backend/mcp_server.py` to `claude_desktop_config.json` using the venv's Python.

## Roadmap

| Phase | What | Status |
|---|---|---|
| 0 | Setup: repo, Docker Postgres, React + Tailwind | Done |
| 1 | Database, seed problems, basic API and setup page | Done |
| 2 | LangGraph interviewer | Done |
| 3 | Code editor and sandboxed execution | Done |
| 4 | Hints, scoring, adaptive difficulty, report | Done |
| 5 | RAG follow-ups and long-term memory | Done |
| 5.5 | Voice mode | Done |
| 6 | MCP server | Done |
| 7 | Streaming, tracing, evals, deployment | Done |

Later ideas: login, more problems, measuring code quality and communication, timed mode, progress charts.

## Why some things are done the way they are

- The LLM never decides if code is correct. The sandbox runs it against tests.
- Scores and difficulty come from a plain Python function so they are predictable.
- Tools (problem bank, judge, retriever, memory) are normal functions, so the API, the agent and the MCP server all share the same code.
