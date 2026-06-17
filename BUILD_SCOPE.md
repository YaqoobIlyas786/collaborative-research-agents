# CSRA — Build Scope & Status

**Companion to:** `ARCHITECTURE.md` (full design v1.1) · `EXPLAINER.md` (plain-English overview)
**This file:** what we built for the seminar + current status.
**Domain:** Computer Science / Machine Learning · **Models:** local & free (Ollama, qwen3:8b) · **Stack:** FastAPI + React

> One-line summary: **A complete, glass-box research workspace where all six agents run for real on a free local model — idea → literature → hypothesis → experiment → analysis → paper → peer review — and the audience can watch exactly how each agent prompts, calls tools, uses memory, and hands off data.**

---

## 1. Status — all six agents are REAL ✅

| Agent | Status | What it does | Real tool |
|-------|--------|--------------|-----------|
| **1 — Literature Review** | ✅ Real | Searches arXiv, writes a grounded review (synthesis, gaps, open questions) with real citations | `search_arxiv` (live) |
| **2 — Hypothesis** | ✅ Real | Reads the review, proposes ranked, grounded, testable hypotheses; human selects one | `novelty_check` |
| **3 — Experiment** | ✅ Real | Reads the hypothesis, finds a real dataset, designs a pre-registered experiment | `recommend_dataset` (live Hugging Face) |
| **4 — Data Analysis** | ✅ Real | Runs the frozen statistical test, reports an honest verdict | `run_analysis` (real stats) |
| **5 — Paper Writing** | ✅ Real | Assembles a manuscript from all artifacts with consistency-checked results | `format_citations` |
| **6 — Peer Review** | ✅ Real | Adversarially reviews the paper; scores + recommendation | `verify_manuscript` |

No stubs remain. Every agent emits a full `AgentStep` trace (prompt, tools, memory, tokens) and uses the LLM when available, with a graceful fallback otherwise.

---

## 2. Each agent — I/O + rigor mechanism

### Agent 1 — Literature Review
- **In:** topic + configurable paper count (1–25). **Tool:** `search_arxiv`. **Out:** `LiteratureReview` (sources w/ links, grounded synthesis, gaps, open questions).
- **Rigor:** grounding enforcement — claims citing a non-retrieved paper are dropped. **Checkpoint:** approve.

### Agent 2 — Hypothesis
- **In:** the review. **Tool:** `novelty_check` (1 − term overlap with the corpus). **Out:** `HypothesisSet` ranked by testability × novelty, grounded.
- **Checkpoint:** human **selects** one (hard gate).

### Agent 3 — Experiment Design
- **In:** selected hypothesis. **Tool:** `recommend_dataset` (live Hugging Face search; curated catalog fallback). **Out:** `ExperimentPlan` (dataset, variables, method, procedure, sample size).
- **Rigor:** success criteria + analysis plan **frozen** before any data (pre-registration). **Checkpoint:** approve.

### Agent 4 — Data Analysis
- **In:** the frozen plan. **Tool:** `run_analysis` (pure-stdlib stats engine — paired t-test w/ real p-value, Cohen's d, 95% CI). **Out:** `AnalysisReport` (descriptive stats, test, verdict supports/rejects/inconclusive).
- **Rigor:** bound to the pre-registered rule; **reproducible** (fixed seed → identical numbers). *Per-seed metrics are simulated and labelled as such; the statistics are real.*

### Agent 5 — Paper Writing
- **In:** all artifacts. **Tool:** `format_citations`. **Out:** `Manuscript` (abstract, intro, methods, results, discussion, conclusion + references).
- **Rigor:** **results-consistency guard** — the Results section must match the analysis verdict or it's auto-repaired (writer may not invent results). References always real (from the tool).

### Agent 6 — Peer Review
- **In:** manuscript + all artifacts. **Tool:** `verify_manuscript` (citation verification, reproducibility, ethics checklist). **Out:** `PeerReview` (scores, weaknesses, strengths, ethics, recommendation accept/minor/major/reject + loop-back suggestion).
- **Rigor:** adversarial; recommendation grounded in the real checks. **Checkpoint:** approve → pipeline done.

---

## 3. Backend (FastAPI) — what we built

1. **Research Project store** — the blackboard: append-only versioned artifacts + checkpoints + `AgentStep` log. **SQLite**.
2. **Orchestrator** — explicit state machine over all six stages with checkpoints + **failure states** (`FAILED / NEEDS_INPUT / REJECTED`).
3. **LLM runtime** (`llm.py`) — wraps **Ollama** (qwen3:8b, `think:false`) with JSON-mode + graceful fallback. Thin provider layer (Groq/Gemini are a config swap).
4. **Tools** — `search_arxiv` (live), `novelty_check`, `recommend_dataset` (live HF), `run_analysis` (stdlib stats), `format_citations`, `verify_manuscript`. Each logs raw args + results into the trace.
5. **Rigor checks** — grounding enforcement, frozen pre-registration, reproducible analysis, results-consistency, citation verification.
6. **Trace emitter** — every agent turn writes a full `AgentStep`. The product's star feature.
7. **API + WebSocket** — `POST /projects`, `/advance`, `/checkpoint`, `GET /steps`, `WS /stream`.

---

## 4. Frontend (React) — what we built

1. **Pipeline timeline** — 6 stage cards (all LIVE), state, checkpoint buttons (Approve / Reject / Select / Retry).
2. **Live data-flow diagram** — animated SVG of agent-to-agent handoffs through the blackboard, with moving packets and live per-edge summaries (papers, ideas, dataset, verdict, refs).
3. **Inspector** (the star) — per-`AgentStep` tabs **Prompt · Plan · Tools · Memory · Output · Tokens** + step scrubber.
4. **Document view** — renders every artifact type: review (clickable arXiv links), hypotheses, experiment plan (🔒 pre-registered), analysis (verdict badge + bar chart + stats), manuscript (sections + references), peer review (scores + recommendation).
5. **Extras** — configurable paper count, dark/light theme toggle (persisted).

---

## 5. The glass-box demo (supports the survey RQs)

- **RQ1 (definition):** Inspector on any agent → **plan → call tool → observe → write output → update memory**. The loop *is* the definition of an LLM-agent.
- **RQ2 (collaboration):** the **Live data flow** diagram + handoffs through the shared blackboard, all six agents.
- **RQ3/RQ4 (products/design):** the running system is the case study; the paper compares it to GPT-Researcher / AutoGen / CrewAI.

---

## 6. Tech & setup (all free)

- **Models:** Ollama + **qwen3:8b** on a separate GPU laptop; graceful fallback if offline. Free hosted options: Groq / Gemini.
- **Backend:** Python 3.9, FastAPI, Pydantic v2, stdlib HTTP (Ollama / arXiv / Hugging Face), SQLite. **No heavy deps** (stats engine is pure stdlib).
- **Frontend:** React + TypeScript + Vite, WebSocket.
- **Run:** `uvicorn` + `vite dev` + Ollama on the GPU box — no cloud, no paid keys.

---

## 7. Build order & progress

| Milestone | Deliverable | Status |
|-----------|-------------|--------|
| M0 — Spine | Project store + state machine + UI shell + mocked agent w/ real traces | ✅ |
| M1 — Agent 1 | Live arXiv literature review + grounding | ✅ |
| M2 — Agent 2 + glass-box | Inspector + scrubber; hypotheses + selection | ✅ |
| M3 — Agent 3 | Experiment design + live HF dataset search + pre-registration | ✅ |
| M4 — Agent 4 | Real statistical analysis + reproducible verdict | ✅ |
| M5 — Agent 5 | Manuscript writing + consistency guard | ✅ |
| M6 — Agent 6 | Adversarial peer review + verification | ✅ |
| polish | Data-flow diagram, theme toggle, paper-count input | ✅ |

**The full pipeline is complete and demonstrates every research question end-to-end.**

---

## 8. Explicitly NOT built (honest scope / future work)

- **Real model training / code execution** — Agent 4 uses *simulated per-seed metrics with real statistics*, not a real training run (safe, no arbitrary code).
- **Vector-DB grounding / embeddings** — grounding & novelty are heuristic (term overlap), not embedding-based.
- **Peer-review loop-back routing** — Agent 6 *recommends* looping back, but doesn't auto-route to an earlier stage yet.
- **Export to LaTeX/DOCX/PDF, version-diff UI, multi-user/auth, cloud deployment.**
- **Paid APIs of any kind.**

These are exactly the kind of honest "Challenges / Future Work" points the survey is about.
