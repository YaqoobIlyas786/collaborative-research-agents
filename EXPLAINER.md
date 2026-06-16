# CSRA — Plain-English Explainer (for mentors & friends)

A simple walkthrough of **what we built, how it works, and why it matters** — no
heavy jargon. For the full technical design see `ARCHITECTURE.md`; for the agreed
build scope see `BUILD_SCOPE.md`.

---

## 1. The one-paragraph pitch

**CSRA (Collaborative Scientific Research Agent)** is a research assistant made of
**six specialised AI agents** that work together like a small research team —
one finds papers, one proposes hypotheses, one designs experiments, one analyses
results, one writes the paper, one peer-reviews it. The twist that makes it good
for our seminar (*"A Survey of LLM-Agents"*) is that it's a **glass box**: you can
*watch* each agent think — see the exact prompt it received, the tools it called,
the memory it used, and the data it passed to the next agent. So it's both a
research tool **and** a live teaching demo of how LLM-agents actually work.

---

## 2. What we have actually built (honest status)

We built the **working core (a "Lean MVP")**, not all six agents:

| Part | Status | Meaning |
|------|--------|---------|
| **Agent 1 — Literature Review** | ✅ **Real** | Really searches arXiv, really reads abstracts, writes a cited review |
| **Agent 2 — Hypothesis** | ✅ **Real** | Reads the review, proposes ranked, testable, cited hypotheses |
| **Agents 3–6** | 🔲 **Stubbed** | They appear in the pipeline and produce placeholder output, so the full flow is visible |
| **The workspace UI** | ✅ **Real** | Pipeline view, the glass-box **Inspector**, document + clickable citations |
| **The "engine"** | ✅ **Real** | Blackboard state, checkpoints, the agent loop, failure handling, traces |

> Why only 2 of 6 agents? On purpose. Two **real** agents are enough to
> demonstrate every concept in the survey, and the design lets us "switch on" the
> other four later without rebuilding anything. (Quality of the writing depends on
> running a local AI model — Ollama — which is the last setup step.)

---

## 3. How it works (the flow, in plain words)

Think of it as an assembly line with a **shared notebook** in the middle.

```
You type a topic
   │
   ▼
[Agent 1] searches arXiv → reads abstracts → writes a cited review  ──► writes to the shared notebook
   │
   ▼  (you click APPROVE — a human checkpoint)
[Agent 2] reads the review from the notebook → proposes hypotheses  ──► writes to the shared notebook
   │
   ▼  (you SELECT the hypothesis to pursue)
[Agents 3–6]  ... stubbed for now ...
```

The "shared notebook" is the key idea (we call it the **blackboard**): agents
never talk to each other directly — they all **read from and write to one shared
project**. That's what makes the whole thing **traceable**: you can always ask
"where did this come from?" and get an exact answer.

After every agent runs, the pipeline **stops and waits for a human** to approve.
The AI never charges ahead on its own — that's the "assistive, not autonomous"
principle.

---

## 4. What each piece of code does

### Backend (the brain) — Python + FastAPI, in `backend/app/`

| File | In plain words |
|------|----------------|
| `models.py` | Defines the "shapes" of our data: a Project, an agent's Output, and a **Step** (one recorded action of an agent). Think of it as the forms everyone fills in. |
| `store.py` | Saves projects to a small local database (SQLite) so they survive restarts. |
| `orchestrator.py` | The **conductor**. A simple state machine that runs the current agent, then stops at a checkpoint. It also handles things going wrong (search failed, no papers found). |
| `tools/arxiv.py` | The **real paper search**. Calls the free arXiv website and returns real papers with real links. No fake data, no API key needed. |
| `llm.py` | The **connection to the AI model** (Ollama, running on your own laptop for free). If the model isn't running, it gracefully falls back so the demo still works. |
| `agents/literature_review.py` | **Agent 1.** Search → ask the AI to summarise → **check every claim cites a real paper** → record everything. |
| `agents/hypothesis.py` | **Agent 2.** Read the review → ask the AI for hypotheses → score their **novelty** with a real calculation → keep only real citations → rank them. |
| `agents/mock_agent.py` | The **stubs** for Agents 3–6 (placeholder output) + the dispatcher that decides which agent runs. |
| `main.py` | The **web server**. Exposes the buttons the UI clicks (create, run, approve…) and a live channel (WebSocket) that pushes updates to the screen instantly. |

### Frontend (the face) — React + TypeScript, in `frontend/src/`

| File | In plain words |
|------|----------------|
| `App.tsx` | The whole screen + the buttons (Create, Run stage, Approve, Select, Retry). |
| `components/PipelineTimeline.tsx` | The row of six stage-cards at the top, showing where we are and which agents are LIVE vs STUB. |
| `components/Inspector.tsx` | **The star feature.** For any agent step, shows tabs: **Prompt, Plan, Tools, Memory, Output, Tokens** — plus a slider to scrub back through steps. This is "watch the agent think." |
| `components/DocumentView.tsx` | Renders the actual review/hypotheses, with **clickable links to the real papers**. |
| `api.ts` / `types.ts` | The wiring that lets the screen talk to the backend. |

---

## 5. The five things worth emphasising (what makes it good)

1. **It's a glass box.** Most AI tools hide their workings. Ours exposes the exact
   prompt, tool calls, memory reads/writes, and token counts for every step. *This
   is the core of our survey demo.*
2. **The sources are real and verifiable.** Agent 1 can only cite papers that
   actually came back from the arXiv search — it **cannot invent a paper**. Every
   citation is a clickable link. (We call this **grounding enforcement**.)
3. **A human is always in control.** The pipeline pauses for approval after every
   stage. The AI assists; it doesn't decide.
4. **It's honest when it fails.** If the search finds nothing, it says *"broaden
   your topic"* instead of making something up.
5. **It's free.** Runs entirely on a laptop — local AI model (Ollama), free arXiv
   search, no paid APIs, no cloud.

---

## 6. A 2-minute demo script (for your mentor)

1. **Type a topic** (e.g. *"contrastive learning for graph neural networks"*) and
   create the project.
2. **Click "Run stage."** Agent 1 searches arXiv live and produces a review with
   **clickable real paper links**.
3. **Open the Inspector** → click the **Prompt** tab: *"this is the exact text the
   agent received."* → **Tools** tab: *"here it called `search_arxiv` and got these
   real papers back."* → **Memory** tab: *"here's what it read and saved."*
   **→ This is RQ1: what an LLM-agent is — plan, tools, memory.**
4. **Click "Approve."** Now Agent 2 reads Agent 1's output from the shared notebook.
   *"This handoff is agents collaborating through shared state."*
   **→ This is RQ2: collaboration paradigms.**
5. **Show the hypotheses** with novelty scores, and **select one.**
6. Mention Agents 3–6 are stubbed and the design expands to them with no rework.

---

## 7. Honest limitations (good to state upfront)

- Only 2 of 6 agents are real (by design — the rest are placeholders).
- Hypothesis/review *quality* depends on the local AI model running; without it we
  use a simpler "extractive" fallback.
- It searches arXiv only (computer-science papers), not every database.
- No experiments are actually run yet (that's a future milestone, and would use a
  fixed public dataset, never arbitrary code).

These aren't weaknesses to hide — they're exactly the kind of "Challenges" our
survey is about.
