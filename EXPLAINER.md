# CSRA — Plain-English Explainer (for mentors & friends)

A simple walkthrough of **what we built, how it works, and why it matters** — no
heavy jargon. For the full technical design see `ARCHITECTURE.md`; for the build
scope see `BUILD_SCOPE.md`.

---

## 1. The one-paragraph pitch

**CSRA (Collaborative Scientific Research Agent)** is a research assistant made of
**six specialised AI agents** that work together like a small research team — one
finds papers, one proposes hypotheses, one designs experiments, one analyses
results, one writes the paper, one peer-reviews it. The twist that makes it good
for our seminar (*"A Survey of LLM-Agents"*) is that it's a **glass box**: you can
*watch* each agent think — see the exact prompt it received, the tools it called,
the memory it used, and the data it passed to the next agent. So it's both a
working research tool **and** a live teaching demo of how LLM-agents actually work.

---

## 2. What we built (honest status)

**All six agents are real and working.** The pipeline runs end-to-end on a free
local AI model.

| Agent | What it really does |
|------|---------------------|
| **1 — Literature Review** | Searches arXiv live, reads abstracts, writes a cited review |
| **2 — Hypothesis** | Reads the review, proposes ranked, testable, cited hypotheses |
| **3 — Experiment** | Finds a real dataset (live Hugging Face search), designs a pre-registered experiment |
| **4 — Data Analysis** | Runs a real statistical test and reports an honest verdict |
| **5 — Paper Writing** | Assembles a structured paper, checking the numbers match the analysis |
| **6 — Peer Review** | Critically reviews the paper, scores it, and recommends accept/revise/reject |
| **The workspace UI** | Pipeline view, animated data-flow diagram, glass-box Inspector, document view |

> One honest caveat: Agent 4 doesn't *train a real model* — it runs **real
> statistics** on **simulated** experiment numbers (clearly labelled). Everything
> else hits real services (arXiv, Hugging Face) and runs real computations.

---

## 3. How it works (the flow, in plain words)

Think of it as an assembly line with a **shared notebook** in the middle.

```
You type a topic
   │
   ▼  [Agent 1] searches arXiv → writes a cited review     ──► shared notebook
   ▼  (APPROVE)
   ▼  [Agent 2] reads the review → proposes hypotheses     ──► shared notebook
   ▼  (SELECT one)
   ▼  [Agent 3] finds a dataset → designs the experiment   ──► shared notebook
   ▼  (APPROVE)
   ▼  [Agent 4] runs the statistics → verdict              ──► shared notebook
   ▼  (APPROVE)
   ▼  [Agent 5] writes the paper                           ──► shared notebook
   ▼  (APPROVE)
   ▼  [Agent 6] peer-reviews the paper → recommendation    ──► shared notebook
   ▼  (APPROVE)  →  Done
```

The "shared notebook" is the key idea (we call it the **blackboard**): agents
never talk to each other directly — they all **read from and write to one shared
project**. That makes everything **traceable** — you can always ask "where did this
come from?" and get an exact answer. And after every agent, the pipeline **stops
and waits for a human** to approve. The AI assists; it never charges ahead on its
own.

---

## 4. What each piece of code does

### Backend (the brain) — Python + FastAPI, in `backend/app/`

| File | In plain words |
|------|----------------|
| `models.py` | The "shapes" of our data: a Project, an agent's Output, and a **Step** (one recorded action). |
| `store.py` | Saves projects to a small local database (SQLite). |
| `orchestrator.py` | The **conductor** — a state machine that runs the current agent, then stops at a checkpoint, and handles failures. |
| `llm.py` | The **connection to the AI model** (Ollama / qwen3). Falls back gracefully if the model is offline. |
| `tools/arxiv.py` | **Live paper search** on arXiv (real papers, real links). |
| `tools/datasets.py` | **Live dataset search** on Hugging Face (real datasets), with an offline catalog fallback. |
| `tools/stats.py` | A small **statistics engine** (t-test, effect size) — pure standard library, no heavy installs. |
| `tools/citations.py` | Formats the real papers into a **reference list**. |
| `tools/review.py` | **Verifies** the paper (citations, reproducibility, ethics). |
| `agents/…` | The six agents: `literature_review`, `hypothesis`, `experiment`, `analysis`, `writing`, `peer_review`. |
| `agents/mock_agent.py` | The dispatcher that routes each stage to its agent. |
| `main.py` | The **web server** — the buttons the UI clicks + a live channel (WebSocket). |

### Frontend (the face) — React + TypeScript, in `frontend/src/`

| File | In plain words |
|------|----------------|
| `App.tsx` | The whole screen + the buttons (Create, Run, Approve, Select), theme toggle, paper count. |
| `components/PipelineTimeline.tsx` | The row of six stage-cards showing progress. |
| `components/DataFlowDiagram.tsx` | The **animated diagram** showing data flowing between agents. |
| `components/Inspector.tsx` | **The star** — for any step: Prompt, Plan, Tools, Memory, Output, Tokens + a scrubber. |
| `components/DocumentView.tsx` | Renders each result: review, hypotheses, experiment plan, analysis (with a chart), paper, and peer review. |

---

## 5. The five things worth emphasising (what makes it good)

1. **It's a glass box.** Most AI tools hide their workings. Ours exposes the exact
   prompt, tool calls, memory reads/writes, and token counts for every step. *This
   is the core of our survey demo.*
2. **Real sources & data, verifiable.** Agent 1 can only cite papers arXiv actually
   returned (it **cannot invent a paper**); Agent 3 finds real datasets on Hugging
   Face. Everything links out.
3. **A human is always in control.** The pipeline pauses for approval at every stage.
4. **Built-in scientific rigor.** Pre-registration freezes the success criteria
   before data (no p-hacking); the analysis is reproducible; the writer can't change
   the numbers; the reviewer verifies citations. It even **says "rejects" or
   "inconclusive"** when the result doesn't hold — it's not rigged to confirm.
5. **It's free.** Runs entirely on our own laptops — local AI model, free APIs, no cloud.

---

## 6. A 3-minute demo script (for your mentor)

1. **Type a topic** (e.g. *"graph neural networks for node classification"*),
   set the paper count, create the project.
2. **Run stage 1.** Agent 1 searches arXiv live → a review with **clickable real papers**.
3. **Open the Inspector** → **Prompt** ("the exact text the agent got") → **Tools**
   ("it called `search_arxiv` and got these papers") → **Memory** ("what it read/saved").
   **→ RQ1: what an LLM-agent is — plan, tools, memory.**
4. **Approve** → watch the **data-flow diagram** animate the handoff to Agent 2.
   **→ RQ2: collaboration via shared state.**
5. Step through **3 → 4 → 5 → 6**: pick a hypothesis, see the real **dataset**, the
   **statistical verdict** (with a chart), the **paper**, and the **peer review**
   (scores + accept/revise/reject).
6. Mention it's all **local and free**, and that it compares to real products like
   GPT-Researcher / AutoGen (RQ3/RQ4).

---

## 7. Honest limitations (good to state upfront)

- Agent 4's experiment numbers are **simulated** (the statistics on them are real);
  we don't train real models.
- Grounding/novelty use **keyword overlap**, not deep semantic embeddings.
- Hugging Face search is **name-based**, so datasets are real but not always the
  canonical benchmark.
- Peer review **recommends** looping back but doesn't auto-route yet.
- No PDF/LaTeX export, single-user only.

These aren't weaknesses to hide — they're exactly the kind of "Challenges" our
survey is about.
