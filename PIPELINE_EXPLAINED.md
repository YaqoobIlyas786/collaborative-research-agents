# The CSRA Pipeline — Explained Simply

A presentation-ready guide to how the Collaborative Scientific Research Agents
(CSRA) system works, in plain language for a seminar audience.

---

## The big picture (one sentence)

**Six AI agents act like a research lab team, passing work down an assembly
line — and a human approves each handoff — to turn a topic into a finished,
peer-reviewed draft paper.**

A good analogy: it's like a **relay race**. Each runner (agent) does one leg,
then hands the baton (the artifact) to the next. A coach (the human) checks the
baton at every exchange before the next runner starts.

---

## The shared whiteboard ("blackboard")

Explain this one idea first and everything else clicks:

> The agents don't talk to each other directly. They all read from and write to
> a **shared whiteboard** (we call it the *blackboard*). Agent 1 writes its
> findings on the board; Agent 2 reads them, adds its own; and so on. That's the
> "collaboration."

---

## The 6 agents, in plain words

| Step | Agent | In one sentence | Real ingredient |
|------|-------|-----------------|-----------------|
| 1 | **Literature Review** | "Go read the existing research and tell me what's known and what's missing." | Live **arXiv** papers + AI summary |
| 2 | **Hypothesis** | "Based on the gaps, propose some testable ideas worth investigating." | AI + a novelty check |
| 3 | **Experiment Design** | "Pick a real dataset and write a precise plan to test the idea." | Live **Hugging Face** dataset search |
| 4 | **Data Analysis** | "Run the planned test and give an honest verdict: supported or not." | Real statistics (paired t-test) |
| 5 | **Paper Writing** | "Write up everything as a proper paper." | AI assembles all 6 sections + references |
| 6 | **Peer Review** | "Critique the paper like a journal reviewer would." | Checks claims, scores, recommends |

---

## The human-in-the-loop (the key selling point)

After **every** agent, the pipeline **stops and waits**. The human can:

- ✅ **Approve** → move to the next agent
- ❌ **Reject** → send it back to redo
- 🔀 **Select** → e.g. choose which hypothesis to pursue

> "The AI never runs unsupervised. A human is the gatekeeper at every step —
> that's what makes it trustworthy."

---

## What flows down the line

```
Topic
  │
  ▼  Literature Review ──▶ [✓ human] ──▶ papers + gaps
  │
  ▼  Hypothesis ─────────▶ [✓ human] ──▶ research ideas
  │
  ▼  Experiment ─────────▶ [✓ human] ──▶ dataset + frozen plan
  │
  ▼  Data Analysis ──────▶ [✓ human] ──▶ verdict (supports / rejects)
  │
  ▼  Paper Writing ──────▶ [✓ human] ──▶ full draft manuscript
  │
  ▼  Peer Review ────────▶ [✓ human] ──▶ reviewer's report
  │
  ▼
DONE → downloadable research paper + review
```

---

## What the audience gets at the end

1. A **complete draft research paper** (abstract → conclusion + references) — downloadable.
2. A **peer-review report** (accept / minor / major + scores).
3. A **glass-box trace** — for each agent you can see its prompt, its tool calls,
   and its reasoning. Nothing is hidden.

---

## Two honesty points to mention (shows maturity)

- The papers (arXiv) and datasets (Hugging Face) are **100% real and live**.
- The experiment's measurements are **simulated**, but the **statistics run on
  them are real and reproducible**. So the system demonstrates the full research
  *workflow* faithfully — it just doesn't train an actual ML model in step 4
  (that's the natural next upgrade).

---

## A 30-second script you can say out loud

> "We built a virtual research lab of six AI agents. You give it a topic. The
> first agent reads real papers and finds the gaps. The second proposes testable
> ideas. The third picks a real dataset and designs the experiment. The fourth
> runs the analysis and gives an honest verdict. The fifth writes the full paper.
> The sixth peer-reviews it. And crucially — a human approves every single
> handoff, so the AI is assisted, never autonomous. The output is a finished,
> citation-backed draft paper you can download."
