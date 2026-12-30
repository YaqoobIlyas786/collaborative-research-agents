# Collaborative Scientific Research Agent (CSRA)

CSRA helps researchers turn a topic into a **draft paper with linked references** and an **automated critique**. Six agents work in sequence, pausing for human review at each stage. Five can use a local language model through Ollama, while Python handles the statistical analysis. Researchers choose which hypothesis to test and can trace the draft’s conclusions back to the analysis and sources.

**Python · FastAPI · SQLite · WebSockets · React · TypeScript · Ollama**

[Sample walkthrough](#follow-a-result-back-to-its-source) · [Engineering highlights](#engineering-highlights) · [Contributions](#selected-contributions) · [Run locally](#run-locally)

## How the six agents work

| Agent | What it does | What you review |
| --- | --- | --- |
| 1. [Literature Review](backend/app/agents/literature_review.py) | Searches arXiv for up to 25 papers and summarises the abstracts. Keeps only claims that cite at least one retrieved paper. | A summary, links to the papers and potential research gaps. |
| 2. [Hypothesis Generation](backend/app/agents/hypothesis.py) | Proposes hypotheses and ranks them by testability and novelty. Less word overlap with paper titles and review claims raises the novelty score. | A ranked list of hypotheses. You choose one to test. |
| 3. [Experiment Design](backend/app/agents/experiment.py) | Searches Hugging Face by topic, then defines a method, variables and success criteria for the chosen hypothesis. | A proposed experiment and a link to the recommended dataset. |
| 4. [Data Analysis](backend/app/agents/analysis.py) | Compares a proposed method with a baseline using a paired t-test on eight pairs of simulated accuracy scores. | The effect size, approximate 95% confidence interval and verdict. |
| 5. [Paper Writing](backend/app/agents/writing.py) | Drafts six sections using earlier outputs and checks that the Results section includes the analysis verdict. | A draft you can download as Markdown, including linked references. |
| 6. [Peer Review](backend/app/agents/peer_review.py) | Matches citations to papers by ID, reviews consistency and reproducibility checks, and flags possible privacy or bias issues in the dataset. | A scored critique with strengths, weaknesses and a recommendation. |

> **What the results mean**
>
> CSRA retrieves real papers and dataset metadata. It runs statistical tests on **simulated measurements** without training or evaluating a model on the recommended dataset. The automated critique helps identify issues for a human reviewer. Scientific conclusions still require independent validation.

## Follow a result back to its source

In a sample run with Ollama disabled, CSRA retrieved five arXiv papers on *self-supervised learning for time-series classification*, drafted six sections and returned a scored critique.

To check whether the draft reflects the evidence, start with its Results section.

1. Select **Data Analysis** on the timeline to compare the two methods’ mean accuracy and check the verdict.
2. Open **Literature Review** to see which papers informed the hypothesis. Follow a reference to read the original abstract.
3. Select a step with the **Inspector** slider. Its tabs show the prompt, tool calls, memory events and token usage for that step.
4. Choose **Return to live** to resume at the current checkpoint. Reviewing earlier work leaves the active stage unchanged.

## Engineering highlights

- **Human approval.** A [Python state machine](backend/app/orchestrator.py) waits for your decision after each stage. Choose one hypothesis at the selection step. At other checkpoints, approve the result or reject it and rerun the stage.
- **Traceable decisions.** [FastAPI](backend/app/main.py) handles project actions and broadcasts updates over WebSockets. [SQLite](backend/app/store.py) stores each project with its output versions, decisions and execution history.
- **Interactive timeline.** The [React interface](frontend/src/App.tsx) keeps review navigation separate from approval controls. The [document panel](frontend/src/components/DocumentView.tsx) builds the Markdown file in the browser.
- **Local language models.** If [Ollama](backend/app/llm.py) is unavailable, the agents use excerpts, templates and rules. A fixed seed makes the [statistical analysis](backend/app/tools/stats.py) reproducible for a given hypothesis.

## Selected contributions

We developed CSRA together for a seminar on AI agents powered by large language models (LLMs).

- [Muhammad Yaqoob Ilyas](https://github.com/YaqoobIlyas786) built the [interactive stage review](https://github.com/YaqoobIlyas786/collaborative-research-agents/commit/c6db69040cd7c003fcb325f467f715404155a52c) and [Markdown download](https://github.com/YaqoobIlyas786/collaborative-research-agents/commit/fbce10aa4a7dc6200bbe9d35d94224eda4b98481) so researchers can revisit earlier outputs and save the draft.
- [NeerajLokwani](https://github.com/NeerajLokwani) built the [initial application](https://github.com/YaqoobIlyas786/collaborative-research-agents/commit/3544e002a232203c0c96d8fe75174b9e1c81966a) and [integrated all six agents](https://github.com/YaqoobIlyas786/collaborative-research-agents/commit/37c29846aaa210a514fe16d58571f774e63b11e1) into a single workflow.

## Run locally

Use Python 3.11 or 3.12 and Node.js 22.12+ with npm. Internet access is required for arXiv. Dataset search falls back to a [local catalogue](backend/app/tools/datasets.py) if Hugging Face is unavailable or returns no matches.

```bash
git clone https://github.com/YaqoobIlyas786/collaborative-research-agents.git
cd collaborative-research-agents
```

### 1. Start the API

From the repository root, use the commands for your system.

<details open>
<summary>macOS or Linux</summary>

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

</details>

<details>
<summary>Windows PowerShell</summary>

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

</details>

Check the [API health endpoint](http://127.0.0.1:8000/health) or explore the [interactive API documentation](http://127.0.0.1:8000/docs).

### 2. Start the web app

Open a second terminal at the repository root. These commands bind the web app to your machine on port 5173.

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [the web app](http://127.0.0.1:5173), keep the default topic and five papers, then click **Create project** and **Run stage**. Review the sources, click **Approve** and run the next stage. Select a hypothesis when prompted. At **Paper Writing**, choose **Download paper** to save the draft.

### 3. Enable local generation (optional)

Start Ollama and run `ollama pull qwen3:8b` to download the default model. Check [Ollama connectivity](http://127.0.0.1:8000/llm/health) through the API. To change the defaults, set these environment variables before starting the backend.

| Variable | Default | Purpose |
| --- | --- | --- |
| `CSRA_OLLAMA_MODEL` | `qwen3:8b` | Choose an installed model. |
| `CSRA_OLLAMA_URL` | `http://localhost:11434` | Point the backend to an Ollama server. |
| `CSRA_LLM_DISABLE` | Unset | Set to `1` to run the workflow without model calls. |
