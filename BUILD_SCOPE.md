# CSRA — What We Will Build (Seminar MVP Scope)

**Companion to:** `ARCHITECTURE.md` (full design v1.1)
**This file:** the *concrete, agreed cut* we actually build for the seminar — nothing more.
**Domain:** Computer Science / Machine Learning · **Models:** local & free (Ollama) · **Stack:** FastAPI + React

> One-line summary: **A working, glass-box research workspace where Agents 1 (Literature Review) and 2 (Hypothesis) run for real on a local free model, Agents 3–6 are stubbed, and the audience can watch exactly how the agents prompt, call tools, use memory, and hand off data.**

---

## 1. What is REAL vs. STUBBED

| Agent | MVP status | What it does in the MVP |
|-------|-----------|--------------------------|
| **1 — Literature Review** | ✅ **REAL** | Searches arXiv/Semantic Scholar, reads abstracts, writes a grounded synthesis (gaps, key methods, open questions) with citations |
| **2 — Hypothesis** | ✅ **REAL** | Reads the review, proposes ranked, grounded, testable hypotheses; human selects one |
| **3 — Experiment** | ⬜ **STUB** | Returns a pre-baked `ExperimentPlan` (fixed CS/ML example) |
| **4 — Data Analysis** | ⬜ **STUB** | Returns a pre-baked `AnalysisReport` (fixed numbers + figure) |
| **5 — Paper Writing** | ⬜ **STUB** | Returns a pre-baked `Manuscript` |
| **6 — Peer Review** | ⬜ **STUB** | Returns a pre-baked `PeerReview` |

**Stubs are real artifacts, not empty boxes:** each stub returns a valid, schema-correct object and emits the same `AgentStep` trace as a live agent — so the full pipeline *shape*, the timeline, the handoffs, and the Inspector all work end-to-end. Promoting a stub to live later changes **only** that agent's implementation.

---

## 2. The two real agents — exact I/O

### Agent 1 — Literature Review (REAL)
- **Input:** a research topic string (+ optional seed papers).
- **Tools:** `search_papers(query)` → arXiv + Semantic Scholar; `fetch_abstract(id)`.
- **Steps (each a visible `AgentStep`):** plan search → call search tool(s) → read results → write grounded synthesis.
- **Output:** `LiteratureReview` { sources[], synthesis (grounded claims), gaps[], open_questions[], key_methods[], confidence }.
- **Guard:** grounding enforcement — every synthesized claim must cite a real source id or it's dropped/retried.
- **Checkpoint:** human approves the review before Agent 2 runs.

### Agent 2 — Hypothesis (REAL)
- **Input:** the approved `LiteratureReview`.
- **Tools:** `novelty_check(claim)` (vector-store lookup against the corpus).
- **Output:** `HypothesisSet` { candidates[] ranked, each with rationale (grounded), novelty, testability }.
- **Checkpoint:** human **selects** one hypothesis (hard gate). Selecting hands off to the stubbed Agent 3.

---

## 3. Backend (FastAPI) — components we build

1. **Research Project store** — the blackboard: append-only versioned artifacts + checkpoints + `AgentStep` log. (SQLite is fine for the MVP; Postgres/pgvector is the expansion target.)
2. **Orchestrator** — explicit state machine: `LIT_REVIEW → HYPOTHESIS → (stubbed rest)`, with checkpoints and the failure states (`RETRYING / FAILED / NEEDS_INPUT / REJECTED`).
3. **Agent runtime** — wraps the local model (Ollama, OpenAI-compatible API) with: prompt assembly, tool-calling loop, JSON-schema output + Pydantic validate-and-retry. One thin `LLMProvider` interface so Groq/Gemini free tiers are a config swap.
4. **Tools** — `search_papers`, `fetch_abstract`, `novelty_check`. (Each logs raw args + raw results into the trace.)
5. **Grounding store** — embed source texts; used for `novelty_check` and grounding enforcement. (A simple in-memory / SQLite-vector store is enough for the MVP.)
6. **Trace emitter** — every agent turn writes a full `AgentStep` (prompt, injected context, tools, memory events, tokens, tokens/sec). **This is the product's star feature — build it first-class from M0.**
7. **API + WebSocket** — `POST /projects`, `/advance`, `/checkpoint`, `GET /steps`, `WS /stream` (live steps).

---

## 4. Frontend (React) — only THREE screens for the MVP

Keep it lean. The Inspector is the one that must be excellent.

1. **Pipeline view** — the 6-stage timeline (2 live, 4 stubbed but visible), current state, checkpoint buttons (Approve / Reject / Select).
2. **Inspector (THE star)** — for any `AgentStep`: tabs **Prompt · Plan · Tools · Memory · Output · Tokens**, plus a **timeline scrubber** and **replay mode** for presenting at your own pace.
3. **Document + citations view** — renders the Literature Review / Hypothesis output with inline citation chips that open the source.

> Deferred to expansion: experiment/analysis plots view, peer-review panel, version-diff viewer, export-to-PDF/LaTeX. (Stubs make their *outputs* visible in the document view, so the pipeline still reads end-to-end.)

---

## 5. The glass-box demo (what the audience sees)

This is what supports the survey's research questions live:
- **RQ1 (definition):** open the Inspector on Agent 1 → watch it **plan → call `search_papers` → observe results → write output → update memory**. The loop *is* the definition of an LLM-agent.
- **RQ2 (collaboration):** show the **handoff** from Agent 1 → Agent 2 — the data-flow map of which review fields fed the hypothesis prompt.
- **RQ3/RQ4 (products/design):** the running system is the case study; the paper compares it to GPT-Researcher / AutoGen / CrewAI.

---

## 6. Tech & setup (all free, runs on a laptop)

- **Models:** Ollama + `llama3.1:8b` or `qwen2.5:7b/14b` (tool-calling capable). Free hosted fallback: Groq / Gemini free tier.
- **Backend:** Python, FastAPI, Pydantic, an Ollama client, SQLite.
- **Frontend:** React + TypeScript + Vite, WebSocket client.
- **Run:** `ollama serve` + `uvicorn` + `vite dev` — no cloud, no paid keys.

---

## 7. Build order

| Milestone | Deliverable |
|-----------|-------------|
| **M0 — Spine** | Project store + state machine + FastAPI/React shell + **one mocked agent emitting real `AgentStep` traces** through a checkpoint. *(Includes the week-1 spike: verify the local model returns schema-valid JSON + tool calls.)* |
| **M1 — Agent 1 live** | Real Literature Review with `search_papers`, grounding enforcement, checkpoint. |
| **M2 — Glass-box + Agent 2** | Inspector (all tabs), replay/scrubber, data-flow map; real Hypothesis agent + selection gate. |
| **(stubs)** | Pre-baked artifacts for Agents 3–6 so the full pipeline shape + handoffs display end-to-end. |

**M0 → M2 = the seminar demo.** Everything else (real Agents 3–6, sandbox analysis runner, export, version diffs, Postgres/pgvector) is the post-seminar expansion — and slots in without touching the spine.

---

## 8. Explicitly NOT building for the seminar

- Real Agents 3, 4, 5, 6 (stubbed).
- Any execution of model-generated code / real experiments (Agent 4 analysis runner is expansion-only; even then it's whitelisted recipes, never arbitrary code).
- Export to LaTeX/DOCX/PDF, version-diff UI, multi-user/auth, cloud deployment.
- Paid APIs of any kind.
