# Collaborative Scientific Research Agent — Architecture & Design

**Project:** Collaborative Scientific Research Agent (CSRA)
**Context:** TU Chemnitz — Web Seminar, 2nd Semester
**Document type:** System architecture & design specification
**Target stack (build phase):** Python (FastAPI) backend + React frontend
**Demo domain:** Computer Science / Machine Learning (arXiv-centric; computational experiments on public datasets)
**Status:** Design v1.1

---

## 1. Purpose & Scope

The CSRA is an end-to-end AI research pipeline that coordinates **six specialized agents** to support the full research lifecycle — from literature discovery to peer-reviewed manuscript. The system is explicitly **assistive, not autonomous**: it accelerates and organizes research while keeping a human-in-the-loop at every consequential decision.

### Design principle

> **Rigor over speed.** Every claim is traceable to a source, every output carries a confidence score, every stage can be rejected by a human, and the entire run is reproducible.

> **Glass-box, not black-box.** Every agent action is fully inspectable: the prompt that was assembled, the data passed in, the plan formed, the tools called, the memory read and written, and the tokens used. The system is designed to *teach* how LLM-agents work, not just to produce output.

### Role as a survey instrument

This project doubles as the **live demo supporting the seminar survey** *"A Survey of LLM-Agents: Definitions, Architectures, Applications, and Challenges."* The transparency layer (§6) is what makes the demo answer the survey's research questions on screen — see the RQ mapping in **§6.8**.

### The two halves

| Half | Agents | Role |
|------|--------|------|
| **Knowledge generation** | 1 Literature Review · 2 Hypothesis · 3 Experiment | Produce new scientific knowledge |
| **Knowledge validation** | 4 Data Analysis · 5 Paper Writing · 6 Peer Review | Validate, refine, and publish that knowledge |

### Scope: Lean MVP now, full pipeline later

The seminar deliverable is a **Lean MVP**, but the architecture is deliberately designed so the MVP is a **strict subset** of the full system — nothing is thrown away when expanding.

**Build for the seminar (real):** Agents **1 (Literature Review)** and **2 (Hypothesis)** end-to-end, one paper-search tool, the grounding store, **one human checkpoint**, and the **full glass-box Inspector (§6)**. Agents **3–6 are stubbed** with pre-baked outputs so the whole pipeline *shape* stays visible and replayable.

**Why this is safely expandable:** every agent obeys the same **contract** (§3) and communicates only through the shared **blackboard** artifact (§2). Promoting a stub to a real agent later = implementing its contract and flipping one flag in the orchestrator — *no change* to the state machine, data model, API, or Inspector. The stubs already emit the same `AgentStep` traces (§7), so the UI needs no rework. Full expansion path in §11.

**"Collaborative" = the agents collaborate** (through shared state), supervised by one researcher. This is a single-user tool; multi-user collaboration is out of scope.

---

## 2. High-Level Architecture

The system follows a **shared-artifact (blackboard) orchestration** pattern. Rather than agents passing messages peer-to-peer, they all read from and write to a single versioned **Research Project** object. An orchestrator advances the pipeline stage by stage, pausing at human checkpoints.

```
┌──────────────────────────────────────────────────────────────────┐
│                         React Workspace (UI)                       │
│  Agent cards · Workflow timeline · Documents · Citations · Reviews │
└───────────────▲──────────────────────────────────┬────────────────┘
                │  WebSocket (live progress)        │  REST (commands)
┌───────────────┴──────────────────────────────────▼────────────────┐
│                       FastAPI Orchestration Layer                  │
│  ┌────────────┐  reads/writes  ┌────────────────────────────────┐ │
│  │ Orchestrator│◀──────────────▶│   Research Project (state)     │ │
│  │ (state machine)              │   versioned, append-only log   │ │
│  └─────┬──────┘                 └────────────────────────────────┘ │
│        │ dispatches stage                                          │
│  ┌─────▼───────────────────────────────────────────────────────┐  │
│  │ Agent Runtime — wraps Anthropic SDK (Claude) + tools         │  │
│  │ A1 Lit · A2 Hypo · A3 Exp · A4 Analysis · A5 Write · A6 Review│  │
│  └─────┬───────────────────────────────────────────────────────┘  │
│        │ tool calls                                                │
│  ┌─────▼──────────┬──────────────┬───────────────┬─────────────┐  │
│  │ Paper search   │ Code/sandbox │ Stats engine  │ Vector store│  │
│  │ (arXiv/S2/PubMed)│ (sims, exec)│ (scipy/stats) │ (citations) │  │
│  └────────────────┴──────────────┴───────────────┴─────────────┘  │
└────────────────────────────────────────────────────────────────────┘
                │
        ┌───────▼────────┐
        │  Persistence   │  Postgres (project + versions) · Object store (artifacts)
        └────────────────┘
```

### Why blackboard, not a message chain

- **Traceability:** a single source of truth makes "where did this claim come from" answerable.
- **Resumability:** a run can pause at a checkpoint for days and resume without replaying messages.
- **Human edits:** a scientist can edit the artifact directly between stages; the next agent reads the edited version.
- **Versioning:** the artifact is append-only, so every stage produces a new immutable snapshot.

---

## 3. The Six Agents

Each agent is defined by a **contract**: what it consumes from the Research Project, what it produces, which tools it may call, and what its checkpoint gate requires before the pipeline advances.

### Agent 1 — Literature Review

| | |
|---|---|
| **Consumes** | Research topic / seed question, optional seed papers, scope constraints |
| **Produces** | `LiteratureReview`: annotated source list, thematic synthesis, identified gaps, key methods, open questions |
| **Tools** | Paper search (arXiv, Semantic Scholar, PubMed, Crossref), PDF/full-text reader, vector store writer (for citation grounding) |
| **Confidence basis** | Source coverage, recency, citation counts, agreement vs. contradiction across sources |
| **Checkpoint** | Human confirms the review is comprehensive and the gaps are real before hypothesis generation |

Output is **grounded**: every synthesized statement links to one or more `Source` records. No ungrounded claims allowed.

### Agent 2 — Hypothesis Generation

| | |
|---|---|
| **Consumes** | `LiteratureReview` (especially gaps + open questions) |
| **Produces** | `HypothesisSet`: ranked candidate hypotheses, each with rationale, novelty assessment, testability, and supporting/contradicting literature |
| **Tools** | Vector store reader (retrieve grounding), novelty check against corpus |
| **Confidence basis** | Testability, novelty vs. existing literature, strength of motivating evidence |
| **Checkpoint** | Human **selects** which hypothesis (or hypotheses) to pursue — a hard gate |

### Agent 3 — Experiment Design

| | |
|---|---|
| **Consumes** | Selected hypothesis |
| **Produces** | `ExperimentPlan`: variables (independent/dependent/control), method, datasets, procedure, expected outcomes, **predefined success criteria**, statistical power/sample-size plan |
| **Tools** | Dataset search, code/sandbox (to scaffold simulations), protocol templates |
| **Confidence basis** | Internal validity, statistical power, feasibility, confound coverage |
| **Checkpoint** | Human approves the protocol **before** any data is generated (pre-registration moment — see §5) |

> **Pre-registration:** success criteria and analysis plan are frozen here, before data exists. This prevents the analysis agent from p-hacking after the fact.

### Agent 4 — Data Analysis

| | |
|---|---|
| **Consumes** | `ExperimentPlan` + experimental/simulation results (uploaded by human or produced by sandbox) |
| **Produces** | `AnalysisReport`: descriptive stats, the **pre-registered** statistical tests, effect sizes, significance, visualizations, and an explicit supports/rejects/inconclusive verdict on the hypothesis |
| **Tools** | Stats engine (scipy/statsmodels), plotting, code/sandbox |
| **Confidence basis** | Statistical power achieved, effect size, assumption checks, multiple-comparison correction |
| **Checkpoint** | Human reviews analysis validity; reproducibility check must pass (see §6) |

The analysis agent is **bound to the pre-registered plan**. Any deviation (extra tests, new subgroups) is flagged as exploratory and labeled separately.

### Agent 5 — Paper Writing

| | |
|---|---|
| **Consumes** | All prior artifacts (review, hypothesis, plan, analysis) |
| **Produces** | `Manuscript`: structured paper (abstract, intro, methods, results, discussion, conclusion, references) with inline citations resolved from the source store |
| **Tools** | Citation formatter (BibTeX/CSL), template/export (LaTeX, DOCX, PDF), figure embedder |
| **Confidence basis** | Coverage of artifacts, citation completeness, internal consistency (do results in text match the analysis report) |
| **Checkpoint** | Human reviews draft before peer review |

The writer **may not invent results** — it can only narrate what is in the artifacts. A consistency check verifies every numeric claim in Results traces to the `AnalysisReport`.

### Agent 6 — Peer Review

| | |
|---|---|
| **Consumes** | `Manuscript` + all upstream artifacts (so it can verify claims against sources) |
| **Produces** | `PeerReview`: structured critique scoring validity, clarity, novelty, reproducibility, weaknesses, ethical concerns, and a publication-readiness recommendation (accept / minor / major / reject) |
| **Tools** | Vector store reader (claim verification), reproducibility checker, ethics checklist |
| **Confidence basis** | Depth of issues found, claim-verification pass rate |
| **Checkpoint** | Human decides: accept review → export, or loop back to an earlier agent for revision |

Agent 6 acts as an **adversarial critic**, deliberately prompted to find flaws rather than affirm. It can recommend looping back to any earlier stage.

> **Domain & sandbox safety (CS/ML demo).** In the chosen domain, an "experiment" is a **computational experiment on a fixed public dataset** (e.g. a small scikit-learn run on a UCI/Kaggle CSV). Agents 3–4 therefore do **not** execute arbitrary model-generated code: Agent 3 selects from a **whitelist of analysis recipes** (parameterized templates), and Agent 4 runs only those vetted functions. This removes the hardest security risk — running untrusted code — while keeping the experiment real. General arbitrary-code sandboxing is deferred to future work.

---

## 4. Orchestration & State Model

### The pipeline as a state machine

```
 CREATED
   └─▶ LIT_REVIEW ──(checkpoint)──▶ HYPOTHESIS ──(checkpoint: select)──▶
       EXPERIMENT ──(checkpoint: approve protocol)──▶ ANALYSIS ──(checkpoint)──▶
       WRITING ──(checkpoint)──▶ PEER_REVIEW ──(checkpoint: decide)──▶ DONE
                                                              │
                          ◀──── revision loop (back to any stage) ────┘
```

Each transition has three states an agent moves through: `pending → running → awaiting_approval`. The orchestrator never auto-advances past a checkpoint; a human action (`approve`, `reject`, `edit`, `select`, `loop_back`) is required.

### Failure & edge states

The happy path is not the only path. Each stage can also enter:

- **`RETRYING`** — output failed schema validation or a grounding check (§5.8); the orchestrator retries with the error fed back, up to *N* times.
- **`FAILED`** — retries exhausted, or a required tool errored unrecoverably (e.g. paper search down). Surfaced to the human with the raw error in the Inspector.
- **`NEEDS_INPUT`** — the agent cannot proceed without the human (e.g. *"found too few relevant papers to synthesize — broaden the topic or add seed papers?"*). The pipeline blocks and asks rather than fabricating.
- **`REJECTED`** — the human rejected the output at a checkpoint; routes to a retry (with feedback) or a loop-back.

These make "what happens when it goes wrong" an explicit, demoable part of the system — and `NEEDS_INPUT` is itself an anti-hallucination guard: the system admits it is stuck instead of inventing.

### Revision loops

Peer review (or any human) can send the project back to an earlier stage. The loop carries **review feedback** as additional context, and produces a **new version** of the downstream artifacts. Old versions are retained (see §5.7 version history).

### Why agents don't talk directly

All inter-agent communication is **through the artifact**. This keeps the system auditable: you can reconstruct exactly what input each agent saw, because it's the artifact snapshot at that version.

---

## 5. Cross-Cutting Rigor Mechanisms

These are the features that distinguish CSRA from a generic "AI writes a paper" tool.

### 5.1 Citations & source tracking
- Every external fact is a `Source` record (DOI, URL, authors, year, retrieved-at, full-text hash).
- Sources are embedded into a **vector store** so later agents retrieve and cite by grounding, not memory.
- Claims carry `source_ids[]`. The UI renders inline citation chips that open the source.

### 5.2 Confidence scores
- Every agent output carries a `confidence` (0–1) plus a **breakdown** of the factors behind it (see each agent's "confidence basis").
- Scores are **calibrated per agent**, not a single opaque number. Low-confidence outputs are visually flagged for closer human review.

### 5.3 Transparent reasoning summaries
- Each agent emits a `reasoning_summary`: a human-readable trace of *why* it produced its output (what it weighed, what it discarded). Not raw chain-of-thought — a curated rationale.

### 5.4 Human approval checkpoints
- Hard gates after every stage. The pipeline **cannot** advance without an explicit human action.
- Strongest gates: hypothesis **selection** (A2) and protocol **approval** (A3, pre-registration).

### 5.5 Pre-registration (anti-p-hacking)
- Success criteria + analysis plan are frozen at the end of Experiment Design, **before** data exists.
- Data Analysis is bound to that plan; deviations are labeled exploratory.

### 5.6 Reproducibility checks
- Any code/simulation runs in a sandbox with a **pinned environment** (dependencies + random seeds recorded).
- A reproducibility check **re-runs** the analysis from raw data and verifies the report's numbers match. Stored as a pass/fail artifact.
- Manuscript export bundles a reproducibility appendix (env, seeds, data hash).

### 5.7 Version history
- The Research Project is **append-only**. Every stage and every revision loop creates an immutable snapshot.
- The UI offers a diff view between versions of any artifact.

### 5.8 Hallucination guards
- **Grounding requirement:** synthesized claims must cite sources (A1, A2).
- **Grounding *enforcement* (not just a rule):** after an agent emits `Claim`s, a post-processing check verifies each `source_id` actually supports the claim — minimally by key-term overlap against the cited source's stored text, optionally by a lightweight entailment/NLI check. Failing claims are dropped or sent back via `RETRYING` (§4). This matters most with small local models, which will otherwise attach wrong or empty citations.
- **Result-consistency check:** numeric claims in the manuscript must match the analysis report (A5).
- **Claim verification:** peer review re-checks manuscript claims against sources (A6).

> Grounding enforcement is also a strong demo moment: the audience can watch the system **reject an ungrounded claim** in real time (§6).

---

## 6. Transparency & Observability Layer ("Glass-Box Mode")

This is the layer that turns the pipeline into a **teaching instrument**. Where §5 keeps the *science* rigorous, §6 keeps the *agents* legible: it exposes exactly how each agent thinks, plans, prompts, transfers data, calls tools, and uses memory. For the seminar, this is the demo's headline feature — it lets the audience *watch* an LLM-agent operate, which is what makes abstract survey concepts concrete.

### 6.1 The anatomy of one agent action (the loop we visualize)

Every agent turn follows the same observable cycle. The UI renders each step of it live:

```
   ┌─────────────────────────────────────────────────────────────┐
   │ 1 INPUT ASSEMBLY   read working memory (artifact snapshot)    │
   │                    + retrieve long-term memory (sources)      │
   │ 2 PROMPT BUILD     system prompt + role + injected context    │
   │                    + tool schemas + required output schema    │
   │ 3 PLAN             model produces a plan / reasoning summary   │
   │ 4 ACT (tool call)  name + JSON args ──▶ tool                   │
   │ 5 OBSERVE          raw tool result ──▶ fed back into context   │
   │      ↑___________ loop 4–5 until the agent is done ___________│
   │ 6 OUTPUT           structured artifact (validated vs schema)  │
   │ 7 MEMORY WRITE     append new version to working memory;       │
   │                    embed new sources into long-term memory    │
   └─────────────────────────────────────────────────────────────┘
```

Each pass is captured as an **`AgentStep`** trace record (schema in §7) so the whole run can be replayed step by step.

### 6.2 Prompt structure made visible

For every model call we expose the **layered prompt** exactly as it was sent — this directly demystifies "how does Claude get asked to do a task":

| Layer | Content shown in the inspector |
|-------|-------------------------------|
| **System prompt** | The agent's role, objective, constraints, and rigor rules (e.g. "you may not invent results") |
| **Injected context** | *Which* artifact version was read, *which* retrieved sources were pasted in, and *why* they were selected |
| **Tool definitions** | The JSON schemas of the tools this agent is allowed to call |
| **Output contract** | The required output schema the model must fill (e.g. `LiteratureReview`) |
| **Token accounting** | Input/output token counts + cost per call |

The audience can literally read the prompt the agent received — including how retrieved evidence was templated into it.

**Concrete example — what the Hypothesis agent (A2) actually receives:**

```text
[SYSTEM]
You are the Hypothesis agent in a scientific research pipeline. Propose
testable, novel hypotheses from the literature review below. RULES: every
hypothesis must cite supporting/contradicting sources by id; do not invent
findings; output JSON matching the HypothesisSet schema.

[CONTEXT — injected from working memory, LiteratureReview v3]
gaps: ["no work compares X and Y in low-data regimes", ...]
open_questions: ["does method Z generalize to domain D?", ...]
retrieved sources (long-term memory, top-k):
  [S12] Smith 2024 — "...low-data regime degrades X by 30%..."
  [S07] Lee 2023  — "...Y is robust but untested on D..."

[TOOLS]  novelty_check(claim) -> {novel: bool, nearest: [source_id]}

[OUTPUT CONTRACT]  HypothesisSet { candidates: [Hypothesis], ... }
```

This makes "how the prompt is structured / how data is passed in" literal — the role, the injected artifact fields, the retrieved evidence, the offered tool, and the required output shape, all for one real call.

### 6.3 Memory model made visible

We expose three explicit memory tiers and log every read/write against them — answering "how do agents store and use memory":

| Tier | What it is | Visualized as |
|------|-----------|---------------|
| **Short-term** | The current context window for one model call (transient) | The assembled prompt + running tool observations |
| **Working memory** | The shared **Research Project** artifact (the blackboard) | Read/write events on the versioned state |
| **Long-term** | The **vector store** of sources & prior findings | Retrieval events: query → top-k sources → relevance scores |

Each `AgentStep` records exactly which memory it read from and what it wrote back, so memory flow is traceable rather than implied.

**Mapping to the agent-memory literature (for the survey).** The three tiers above are an *implementation* view; the survey taxonomy usually splits memory into **episodic** (past actions/observations), **semantic** (facts/knowledge), and **procedural** (skills/policies). In CSRA: the vector store of sources is **semantic** memory; the append-only `AgentStep` log is a nascent **episodic** memory; **procedural** memory is currently fixed in the agents' prompts/code (no *learned* skills yet). Stating plainly that the system has no learned procedural memory is an honest "Challenges" point, not a flaw to hide.

**Context-window management (critical for local models, §8.1).** Small local models have small, slow context windows, so later agents must **not** raw-concatenate all upstream artifacts. Working memory is fed in via **summaries + targeted retrieval over the artifacts** (e.g. Agent 5 pulls the specific analysis numbers and section-relevant claims, not the whole project). The Inspector shows which slices were injected — turning a hard engineering constraint into a visible teaching point about how agents cope with limited context.

### 6.4 Data transfer between agents (handoffs) made visible

Because the system uses a **blackboard** (§2), every handoff is a concrete, inspectable event rather than a hidden message. At each stage transition the UI shows:

- `produced_from_version` — which exact snapshot the agent read.
- A **diff** between the input snapshot and the output snapshot (what this agent added/changed).
- A **field-level data-flow map**: which fields of the upstream artifact fed which part of this agent's prompt (e.g. *"`LiteratureReview.gaps` → Hypothesis agent's context block"*).

This makes "how is data passed from one agent to the next" a visible, clickable trace.

### 6.5 Tool calls made visible

For every tool invocation we surface: the **tool name**, the **raw JSON arguments** the model produced, the **raw result** returned, latency, success/error, and how the result was fed back into the next context. Nothing about tool use is hidden behind a summary — the audience sees the model decide to call `search_arxiv(...)`, the exact query, and the raw papers that came back.

### 6.6 UI — the Inspector & step-through replay

- **Inspector panel** — pinned to any agent card; tabs for *Prompt · Plan · Tools · Memory · Output · Tokens*.
- **Timeline scrubber** — drag through every `AgentStep` of the whole run; the workspace state rewinds to that moment.
- **Replay mode** — re-run a finished project as an animation, stepping the loop in §6.1 at presentation pace.
- **Live mode** — during a real run, steps stream in over WebSocket as they happen.
- **Token/cost meter** — running totals per agent and per run.

Two audiences, one layer: a researcher uses the Inspector to *trust* an output; the seminar audience uses it to *understand* how agents work.

### 6.7 Privacy & noise control

Glass-box mode exposes internals, so: reasoning summaries are **curated rationales**, not raw chain-of-thought; secrets/API keys are redacted from displayed prompts; and the inspector has a "concise / full" toggle so a live demo isn't drowned in tokens.

### 6.8 Mapping the demo to the survey's research questions

The transparency layer is explicitly designed so each survey RQ has something concrete to *show*, not just tell:

| Research Question | What the demo shows on screen |
|-------------------|-------------------------------|
| **RQ1 — How are LLM-agents defined, and what are their core characteristics?** | The §6.1 loop *is* the definition made visible: an LLM that **plans**, **uses tools**, **observes**, and **maintains memory** toward a goal. Each characteristic maps to an inspector tab (Plan / Tools / Memory). |
| **RQ2 — How have LLM–agent collaboration paradigms evolved?** | The demo **exemplifies one modern paradigm** — blackboard orchestration + role specialization + human-in-the-loop. The *evolution* (single-agent → ReAct → Reflexion → multi-agent debate → orchestrator–worker) is a **literature** story for the paper; the demo gives it a concrete anchor, and the handoff view (§6.4) shows collaboration-through-shared-state live. |
| **RQ3 — What are the main application areas and products of LLM-agents?** | CSRA is one **application** (scientific research). For breadth the paper surveys real products — **GPT-Researcher, AutoGPT, Devin, AutoGen, CrewAI, LangGraph** — and CSRA's live tool-use (arXiv/Semantic Scholar) grounds the discussion in something running. |
| **RQ4 — Analyze the actual design concept of a typical agent product.** | CSRA is the dissected case study (§2 architecture, §4 state machine, §5 rigor, §6 agent loop/prompt/memory/tools, §9 API). **Strengthen it by positioning CSRA against a real system** — e.g. "like GPT-Researcher, but with enforced checkpoints, grounding enforcement, and a glass-box trace" — so RQ4 becomes a comparison, not a self-description. |

> **Honest framing:** the demo *exemplifies* concepts; it does not *survey* them. RQ2–RQ4 still require a literature review in the paper — the demo makes the concepts concrete, not complete.

> **Presentation tip:** structure the live demo as a walk down this table — start one agent, open the Inspector, and narrate RQ1 from the actual prompt/plan/tools/memory on screen; then show a handoff for RQ2.

---

## 7. Data Model (core schemas)

Illustrative — final types live in the build phase. Shown as Pydantic-style for the FastAPI backend.

```python
class Source:
    id: str
    title: str
    authors: list[str]
    year: int
    venue: str | None
    doi: str | None
    url: str | None
    retrieved_at: datetime
    fulltext_hash: str | None
    embedding_id: str | None        # link to vector store

class Claim:
    text: str
    source_ids: list[str]           # grounding — empty list is disallowed for synthesis
    confidence: float

class AgentOutput:                  # base for every artifact
    agent: AgentName
    version: int
    confidence: float
    confidence_breakdown: dict[str, float]
    reasoning_summary: str
    created_at: datetime
    produced_from_version: int      # which project snapshot it read

class LiteratureReview(AgentOutput):
    sources: list[Source]
    synthesis: list[Claim]
    gaps: list[str]
    open_questions: list[str]
    key_methods: list[str]

class Hypothesis:
    statement: str
    rationale: list[Claim]
    novelty: float
    testability: float
    supporting_ids: list[str]
    contradicting_ids: list[str]

class HypothesisSet(AgentOutput):
    candidates: list[Hypothesis]    # ranked
    selected_index: int | None      # set by human at checkpoint

class ExperimentPlan(AgentOutput):
    variables: dict                 # independent / dependent / control
    method: str
    datasets: list[str]
    procedure: list[str]
    success_criteria: list[str]     # FROZEN at approval (pre-registration)
    analysis_plan: list[str]        # FROZEN
    sample_size: int | None
    power: float | None

class AnalysisReport(AgentOutput):
    descriptive: dict
    tests: list[dict]               # name, statistic, p, effect_size, ci
    figures: list[str]              # artifact refs
    verdict: Literal["supports","rejects","inconclusive"]
    deviations: list[str]           # exploratory analyses, flagged
    reproducibility: Literal["pass","fail","not_run"]

class Manuscript(AgentOutput):
    sections: dict[str, str]        # abstract, intro, methods, ...
    references: list[str]           # source ids, resolved to CSL
    figures: list[str]

class PeerReview(AgentOutput):
    scores: dict[str, float]        # validity, clarity, novelty, reproducibility
    weaknesses: list[str]
    ethical_concerns: list[str]
    claim_verification: dict        # passed / total
    recommendation: Literal["accept","minor","major","reject"]
    loop_back_to: AgentName | None

class ResearchProject:
    id: str
    topic: str
    stage: Stage
    status: Literal["pending","running","awaiting_approval"]
    versions: list[AgentOutput]     # append-only log across all agents
    checkpoints: list[Checkpoint]   # human decisions, audited
    steps: list[AgentStep]          # glass-box trace log (§6) — append-only

# --- Glass-box trace (§6) ---

class ToolCall:
    name: str
    args: dict                      # raw JSON args the model produced
    result: Any                     # raw tool result
    latency_ms: int
    ok: bool
    error: str | None

class MemoryEvent:
    tier: Literal["short_term","working","long_term"]
    op: Literal["read","write"]
    detail: dict                    # e.g. retrieval query + top-k source ids + scores

class AgentStep:                    # one pass of the §6.1 loop, fully inspectable
    project_id: str
    agent: AgentName
    index: int                      # ordering within the run
    system_prompt: str
    injected_context: dict          # artifact version read, sources templated in, why
    tool_schemas: list[dict]        # tools offered to the model
    output_schema: str              # required output contract
    plan: str                       # reasoning summary / plan
    tool_calls: list[ToolCall]
    memory_events: list[MemoryEvent]
    input_tokens: int
    output_tokens: int
    tokens_per_sec: float           # local-model perf signal (§8.1)
    cost_usd: float                 # 0.0 for local Ollama; set only for a paid fallback
    produced_version: int | None    # artifact version this step wrote, if any
    timestamp: datetime
```

---

## 8. Build-Phase Tech Stack

### Backend — Python / FastAPI
- **FastAPI** — REST + WebSocket endpoints.
- **LLM runtime — local & free-first via Ollama** (see §8.1). Agents run on locally hosted open-weight models; no per-token cost. A thin **provider abstraction** keeps the option to swap in a free hosted API (Groq, Google Gemini free tier) or a paid API later without touching agent code.
- **Tool use** — each agent's tools (paper search, sandbox, stats) exposed via the model's tool-calling interface; model choice is constrained to tool-capable open models (§8.1).
- **Orchestrator** — explicit state machine (e.g. `transitions` lib or hand-rolled) — *not* an opaque agent loop, so checkpoints are enforceable.
- **Postgres** — project + append-only version log. **pgvector** for citation grounding store.
- **Object storage** (S3/MinIO) — figures, PDFs, exported manuscripts, datasets.
- **Sandbox** — isolated container (e.g. restricted Docker) for running simulations/analysis code reproducibly with pinned envs + seeds.
- **Celery / task queue** — long-running agent stages run async; WebSocket pushes progress.

> Keep all infra **free/self-hostable too**: Postgres + pgvector, MinIO, and Ollama all run locally in Docker with zero licensing cost — the whole stack runs on a student laptop.

### 8.1 Free / local LLM strategy (Ollama-first)

**No funds → no paid APIs.** Agents run on **open-weight models served locally by [Ollama](https://ollama.com)**, which exposes an OpenAI-compatible HTTP endpoint. Cost per token is zero; the only constraint is local hardware.

**Tool calling is non-negotiable** for this design, so model choice is limited to open models that support native tool/function calling in Ollama:

| Use | Suggested free model (Ollama) | Notes |
|-----|------------------------------|-------|
| Reasoning agents (Hypothesis, Analysis, Peer Review) | `qwen2.5:14b` or `llama3.1:8b` | Strong tool-calling + reasoning; 14B needs ~10–12 GB VRAM/RAM |
| Volume agents (Lit Review, Writing) | `llama3.1:8b` or `mistral:7b` | Fast, good enough for synthesis/drafting |
| Low-resource fallback | `qwen2.5:7b` / `phi4` / `gemma2:9b` | Runs on 8–16 GB laptops (quantized) |
| Optional reasoning boost | `deepseek-r1:7b` | Exposes explicit reasoning — pairs nicely with the glass-box "Plan" tab (§6.2) |

**Structured output** — use Ollama's `format: json` / JSON-schema mode to force outputs into the artifact schemas (§7), with a Pydantic-validated retry loop when a small model returns malformed JSON.

**If a laptop can't run a model locally**, the provider abstraction allows free **hosted** fallbacks at zero cost: **Groq** (free tier, very fast, Llama/Qwen) and **Google Gemini API** (generous free tier). Same agent code, config-only switch.

**Right-sizing for a student demo:** the §6 glass-box demo only needs *one or two* agents running live to illustrate every research question — so even an 8B model on a laptop is enough for a convincing presentation. Larger pipeline runs can be done offline ahead of time and replayed (§6.6 replay mode).

**Cost/latency meter (§6.6) under local models:** since tokens are free, the meter emphasizes **latency + tokens/sec + token counts** rather than USD — itself a useful teaching signal about local-model performance.

**Trade-offs to acknowledge in the seminar:** small local models are weaker at long-context synthesis, multi-step tool use, and strict JSON adherence than frontier APIs. Mitigations already in the design: hard human checkpoints (§5.4), schema validation + `RETRYING` (§4), grounding *enforcement* (§5.8), and context-window management via summaries + retrieval rather than raw concatenation (§6.3). This is an honest "Challenges" point for the survey.

### Frontend — React
- **React + TypeScript**, Vite.
- **WebSocket client** — live agent progress, streaming reasoning summaries.
- **Workspace views:**
  - **Pipeline timeline** — six stages, current state, checkpoints.
  - **Agent cards** — per-agent status, confidence, reasoning summary, output preview.
  - **Document view** — rendered artifacts (review, manuscript) with inline citation chips.
  - **Citations panel** — source list, grounding links.
  - **Experiment/analysis view** — plots, stats tables, reproducibility badge.
  - **Review panel** — peer-review comments, scores, accept/loop-back controls.
  - **Version history** — snapshot diff viewer.
  - **Inspector (glass-box, §6)** — per-step tabs (Prompt · Plan · Tools · Memory · Output · Tokens), timeline scrubber, replay mode, token/cost meter.
  - **Data-flow map** — field-level handoff view showing how each upstream artifact field fed the next agent's prompt.
- **Export** — LaTeX / DOCX / PDF, with reproducibility appendix.

### External data tools
- arXiv API, Semantic Scholar API, PubMed/Entrez, Crossref — for Literature Review and citation resolution.

---

## 9. API Surface (sketch)

```
POST   /projects                      create project (topic, scope)
GET    /projects/{id}                 full project + current stage
POST   /projects/{id}/advance         run the current stage's agent
POST   /projects/{id}/checkpoint      human action: approve|reject|edit|select|loop_back
GET    /projects/{id}/versions        version history
GET    /projects/{id}/versions/{v}    snapshot
POST   /projects/{id}/data            upload experimental results / dataset
GET    /projects/{id}/export?fmt=pdf  export manuscript bundle
GET    /projects/{id}/steps           glass-box trace log (§6) for replay
GET    /projects/{id}/steps/{i}       full AgentStep (prompt, tools, memory, tokens)
WS     /projects/{id}/stream          live progress + reasoning summaries + steps
```

---

## 10. Key Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| **Hallucinated findings** | Grounding requirement + result-consistency check + peer-review claim verification (§5.8) |
| **p-hacking / HARKing** | Pre-registration freezes criteria before data (§5.5) |
| **Non-reproducible results** | Sandboxed pinned env + seeds + re-run verification (§5.6) |
| **Over-trust / automation bias** | Hard human checkpoints + calibrated, broken-down confidence scores (§5.2, §5.4) |
| **Citation drift** | Sources stored with hashes + vector grounding; writer cites from store, not memory |
| **Ethical issues missed** | Dedicated ethics checklist in peer review (A6) |
| **Cost** | Local open-weight models via Ollama — zero per-token cost (§8.1); free hosted fallbacks (Groq/Gemini) if needed |
| **Weak small-model output (bad JSON, shaky tool use)** | Schema validation + retry loop, hard human checkpoints, grounding requirement; size models up only where reasoning demands it (§8.1) |
| **Local latency** | Async stages + queue; for the demo, run heavy stages offline and use replay mode (§6.6) |
| **Over-scoping (not finishing)** | Lean MVP cut-line — Agents 1–2 live, 3–6 stubbed (§1 scope, §11); full pipeline is a strict-subset expansion |
| **Ungrounded citations from small models** | Grounding *enforcement* check + `RETRYING` state (§5.8, §4) |
| **Context overflow on small models** | Summaries + retrieval over artifacts instead of raw concatenation (§6.3) |

---

## 11. Suggested Roadmap

1. **M0 — Spine:** Research Project model, orchestrator state machine, FastAPI + React shell, one mocked agent end-to-end through a checkpoint — **emitting `AgentStep` traces from day one** so glass-box mode isn't bolted on later.
2. **M1 — Knowledge generation:** Agents 1–3 with real tools (paper search, grounding store, experiment templates).
3. **M2 — Glass-box layer (§6):** Inspector panel, step-through replay, prompt/memory/tool/data-flow views, token meter. *Prioritized early — this is the seminar demo's core.*
4. **M3 — Validation:** Agents 4–6, sandbox + stats engine, reproducibility check.
5. **M4 — Rigor layer:** confidence calibration, version diffs, pre-registration freeze, export bundle.
6. **M5 — Polish:** UI workspace refinement, revision loops, ethics checklist, evaluation against real papers.

> **MVP boundary (seminar):** ship **M0 → M2** with Agents **1–2 live** and **3–6 stubbed**. This demos every research question on a laptop, at zero cost, with no sandbox risk.
>
> **Expansion path (no rework):** because all agents share one contract (§3) and the blackboard (§2), reaching the full pipeline is incremental — promote each stub to live (M3 adds Agents 3–4 + the safe whitelisted-analysis runner; M4 adds the rigor layer; M5 polish). The state machine, data model, API, and Inspector are unchanged. **The MVP is a strict subset, not a throwaway prototype.**

---

## 12. Open Design Questions (for the seminar)

- **Evaluation (proposed, not just open):** for the MVP, evaluate Agents 1–2 with a lightweight **rubric** — *grounding accuracy* (% of claims whose citations actually support them), *coverage* (key papers found vs. a hand-curated set for a known topic), and *hypothesis quality* (expert rating of novelty/testability). Stretch goal: reproduce one known result end-to-end and compare. Fully automated evaluation of "good research" remains genuinely open.
- **Scope of autonomy:** should Agent 3 ever execute experiments itself, or only design them?
- **Domain breadth:** general-purpose vs. specialized to one field (the tools and rigor checks differ a lot between, say, ML and wet-lab biology).
- **Human workload:** six checkpoints may be heavy — which can be "soft" (notify) vs. "hard" (block)?
- **Failure transparency:** how does the system communicate "I couldn't find enough literature to proceed"?

---

*End of design v1.1 — adds Lean-MVP scope & expansion path, CS/ML domain + safe analysis sandbox, failure states, grounding enforcement, context-window management, sharpened RQ mapping, and an evaluation plan.*
