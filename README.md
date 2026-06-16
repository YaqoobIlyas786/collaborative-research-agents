# CSRA — Collaborative Scientific Research Agent

A 6-agent scientific-research pipeline that doubles as a **glass-box demo** of how
LLM-agents work (for the seminar survey *"A Survey of LLM-Agents"*).

- **Design:** [`ARCHITECTURE.md`](ARCHITECTURE.md) (full system, v1.1)
- **Build scope:** [`BUILD_SCOPE.md`](BUILD_SCOPE.md) (the Lean MVP we actually build)

## Status: M0 spine ✅

The skeleton runs end-to-end with **mocked agents** — no real LLM yet. You can
create a project, run each stage, inspect the full agent trace, and pass
checkpoints. Agents 1–2 become real in M1 (Ollama); 3–6 stay stubbed.

```
┌─ frontend (React + Vite, :5173) ─┐     ┌─ backend (FastAPI, :8000) ─┐
│  Pipeline timeline                │ ←→  │  state machine             │
│  Inspector (prompt/tools/memory…) │ WS  │  mocked agents → traces    │
│  Document + citations             │REST │  SQLite blackboard         │
└───────────────────────────────────┘     └────────────────────────────┘
```

## Run it (two terminals)

**1. Backend**
```bash
cd backend
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
./.venv/bin/uvicorn app.main:app --reload --port 8000
```

**2. Frontend**
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**, create a project, and click **Run stage**.
Then open the **Inspector** tabs to see the prompt, tool calls, memory events,
and tokens for each agent step — and use the slider to scrub through steps.

## What's next (M1)

Swap the `literature_review` and `hypothesis` mocks in
`backend/app/agents/mock_agent.py` for real Ollama-backed agents. Nothing else
(state machine, API, UI, traces) needs to change — that's the point of the spine.
