"""Mocked agents for the M0 spine.

These produce NO real intelligence — every output is hardcoded. But each one
emits a realistic, fully-populated `AgentStep` trace so the glass-box Inspector,
the pipeline timeline, and the handoffs all work end-to-end. In M1 the
`literature_review` and `hypothesis` mocks get swapped for real Ollama-backed
agents; the rest stay mocked for the seminar (see BUILD_SCOPE.md).
"""
from __future__ import annotations

import time
from typing import List, Tuple

from ..models import AgentOutput, AgentStep, MemoryEvent, ToolCall, ResearchProject


def _step_base(project: ResearchProject, agent: str, version: int) -> dict:
    """Common scaffolding for an AgentStep."""
    return {
        "project_id": project.id,
        "agent": agent,
        "index": len(project.steps),
        "produced_version": version,
    }


def _mock_lit_review(project: ResearchProject, version: int) -> Tuple[AgentOutput, AgentStep]:
    topic = project.topic
    # A fake "tool call" so the Tools tab in the Inspector has real content.
    tool_call = ToolCall(
        name="search_papers",
        args={"query": topic, "sources": ["arxiv", "semantic_scholar"], "limit": 3},
        result=[
            {"id": "S12", "title": f"A Survey of {topic}", "year": 2024},
            {"id": "S07", "title": f"Robustness in {topic} under low data", "year": 2023},
            {"id": "S21", "title": f"Open challenges in {topic}", "year": 2025},
        ],
        latency_ms=420,
        ok=True,
    )
    sources = [
        {"id": "S12", "title": f"A Survey of {topic}", "authors": ["A. Smith"], "year": 2024},
        {"id": "S07", "title": f"Robustness in {topic} under low data", "authors": ["B. Lee"], "year": 2023},
        {"id": "S21", "title": f"Open challenges in {topic}", "authors": ["C. Ng"], "year": 2025},
    ]
    data = {
        "sources": sources,
        "synthesis": [
            {"text": f"{topic} has matured rapidly but evaluation remains inconsistent.",
             "source_ids": ["S12"], "confidence": 0.8},
            {"text": f"Performance of {topic} degrades sharply in low-data regimes.",
             "source_ids": ["S07"], "confidence": 0.74},
        ],
        "gaps": [
            f"No standardized benchmark compares {topic} methods head-to-head.",
            f"Low-data behavior of {topic} is under-explored.",
        ],
        "open_questions": [
            f"Does {topic} generalize across domains?",
            f"Which {topic} method is most sample-efficient?",
        ],
        "key_methods": ["baseline-A", "method-B", "method-C"],
    }
    step = AgentStep(
        **_step_base(project, "literature_review", version),
        system_prompt=(
            "You are the Literature Review agent. Search for relevant papers, read "
            "them, and produce a GROUNDED synthesis (every claim must cite a source "
            "id). Identify gaps, key methods, and open questions. Output JSON "
            "matching the LiteratureReview schema."
        ),
        injected_context={
            "topic": topic,
            "seed_papers": [],
            "note": "First stage — no upstream artifact to read yet.",
        },
        tool_schemas=[{
            "name": "search_papers",
            "description": "Search arXiv + Semantic Scholar for papers.",
            "parameters": {"query": "str", "sources": "list[str]", "limit": "int"},
        }],
        output_schema="LiteratureReview",
        plan=(
            f"1) Search for '{topic}'. 2) Read top abstracts. 3) Cluster into themes. "
            "4) Extract gaps + open questions. 5) Write grounded synthesis with citations."
        ),
        tool_calls=[tool_call],
        memory_events=[
            MemoryEvent(tier="long_term", op="write",
                        detail={"embedded_sources": ["S12", "S07", "S21"]}),
            MemoryEvent(tier="working", op="write",
                        detail={"artifact": "LiteratureReview", "version": version}),
        ],
        input_tokens=1240, output_tokens=560, tokens_per_sec=38.5,
    )
    out = AgentOutput(
        agent="literature_review", stage="lit_review", version=version,
        confidence=0.77,
        confidence_breakdown={"coverage": 0.7, "recency": 0.85, "agreement": 0.76},
        reasoning_summary=(
            "Found 3 representative sources. Two consistent themes (maturity, "
            "low-data fragility); flagged the missing standardized benchmark as the "
            "clearest gap to motivate a hypothesis."
        ),
        produced_from_version=version,
        data=data,
    )
    return out, step


def _mock_hypothesis(project: ResearchProject, version: int) -> Tuple[AgentOutput, AgentStep]:
    topic = project.topic
    review = project.latest_for_stage("lit_review")
    gaps = review.data.get("gaps", []) if review else []
    tool_call = ToolCall(
        name="novelty_check",
        args={"claim": f"A sample-efficient {topic} method beats baselines in low-data."},
        result={"novel": True, "nearest": ["S07"]},
        latency_ms=130, ok=True,
    )
    data = {
        "candidates": [
            {"statement": f"A regularized {topic} method improves low-data accuracy by >10% vs. baseline-A.",
             "rationale": [{"text": "Low-data fragility is documented.", "source_ids": ["S07"]}],
             "novelty": 0.72, "testability": 0.88,
             "supporting_ids": ["S07"], "contradicting_ids": []},
            {"statement": f"{topic} performance gains plateau beyond mid-sized datasets.",
             "rationale": [{"text": "Maturity suggests diminishing returns.", "source_ids": ["S12"]}],
             "novelty": 0.55, "testability": 0.8,
             "supporting_ids": ["S12"], "contradicting_ids": []},
        ],
        "selected_index": None,
    }
    step = AgentStep(
        **_step_base(project, "hypothesis", version),
        system_prompt=(
            "You are the Hypothesis agent. From the literature review, propose "
            "ranked, testable, NOVEL hypotheses. Every hypothesis must cite "
            "supporting/contradicting sources by id. Output JSON matching the "
            "HypothesisSet schema."
        ),
        injected_context={
            "from_artifact": "LiteratureReview",
            "read_version": review.version if review else None,
            "gaps": gaps,
            "open_questions": review.data.get("open_questions", []) if review else [],
        },
        tool_schemas=[{
            "name": "novelty_check",
            "description": "Check a claim's novelty against the corpus.",
            "parameters": {"claim": "str"},
        }],
        output_schema="HypothesisSet",
        plan=(
            "1) Read gaps + open questions. 2) Draft candidate hypotheses targeting "
            "the clearest gap. 3) novelty_check each. 4) Rank by testability x novelty."
        ),
        tool_calls=[tool_call],
        memory_events=[
            MemoryEvent(tier="working", op="read",
                        detail={"artifact": "LiteratureReview",
                                "fields": ["gaps", "open_questions"]}),
            MemoryEvent(tier="long_term", op="read",
                        detail={"query": "low-data " + topic, "top_k": 3}),
            MemoryEvent(tier="working", op="write",
                        detail={"artifact": "HypothesisSet", "version": version}),
        ],
        input_tokens=980, output_tokens=410, tokens_per_sec=41.2,
    )
    out = AgentOutput(
        agent="hypothesis", stage="hypothesis", version=version,
        confidence=0.7,
        confidence_breakdown={"testability": 0.84, "novelty": 0.64, "evidence": 0.62},
        reasoning_summary=(
            "Targeted the 'low-data' gap as most testable. Hypothesis 1 ranked top "
            "(high testability + acceptable novelty). Awaiting human selection."
        ),
        produced_from_version=review.version if review else 0,
        data=data,
    )
    return out, step


def _mock_generic(stage: str, agent: str):
    """Placeholder mock for the agents we keep stubbed in the MVP (3-6)."""
    def runner(project: ResearchProject, version: int) -> Tuple[AgentOutput, AgentStep]:
        step = AgentStep(
            **_step_base(project, agent, version),
            system_prompt=f"[STUB] {agent} agent — returns a pre-baked artifact.",
            injected_context={"note": "Stubbed in the seminar MVP (see BUILD_SCOPE.md §1)."},
            output_schema=stage,
            plan=f"Stub: emit a fixed {stage} artifact so the pipeline shape stays visible.",
            memory_events=[MemoryEvent(tier="working", op="write",
                                       detail={"artifact": stage, "version": version})],
            input_tokens=0, output_tokens=0,
        )
        out = AgentOutput(
            agent=agent, stage=stage, version=version, confidence=0.0,
            reasoning_summary=f"Stubbed {agent} output (M0/MVP placeholder).",
            produced_from_version=version,
            data={"placeholder": True,
                  "note": f"Pre-baked {stage} artifact. Promote to a real agent post-seminar."},
        )
        return out, step
    return runner


# Registry: stage -> function(project, version) -> (AgentOutput, AgentStep)
AGENT_RUNNERS = {
    "lit_review": _mock_lit_review,
    "hypothesis": _mock_hypothesis,
    "experiment": _mock_generic("experiment", "experiment"),
    "analysis": _mock_generic("analysis", "analysis"),
    "writing": _mock_generic("writing", "writing"),
    "peer_review": _mock_generic("peer_review", "peer_review"),
}


def run_agent_for_stage(
    project: ResearchProject, stage: str
) -> Tuple[AgentOutput, AgentStep, str]:
    """Dispatch to the agent that owns this stage.

    Returns (output, step, status). REAL agents (M1+) may return a non-default
    status like "needs_input" or "failed"; mocked agents always park at the
    "awaiting_approval" checkpoint.
    """
    version = len(project.versions) + 1

    # Agent 1 is REAL (M1): real arXiv search + Ollama synthesis.
    if stage == "lit_review":
        from .literature_review import run_literature_review
        return run_literature_review(project, version)

    # Agent 2 is REAL (M2): grounded hypotheses + novelty_check.
    if stage == "hypothesis":
        from .hypothesis import run_hypothesis
        return run_hypothesis(project, version)

    # Agent 3 is REAL (M3): dataset recommendation + pre-registered experiment plan.
    if stage == "experiment":
        from .experiment import run_experiment
        return run_experiment(project, version)

    # Agent 4 is REAL (M4): pre-registered statistical analysis + verdict.
    if stage == "analysis":
        from .analysis import run_analysis
        return run_analysis(project, version)

    # Agent 5 is REAL (M5): assembles the manuscript with a consistency guard.
    if stage == "writing":
        from .writing import run_writing
        return run_writing(project, version)

    # Agent 6 is REAL (M6): adversarial peer review + verification.
    if stage == "peer_review":
        from .peer_review import run_peer_review
        return run_peer_review(project, version)

    # (No stubs remain — all six agents are real.)
    runner = AGENT_RUNNERS[stage]
    time.sleep(0.4)  # so the 'running' state is briefly visible
    output, step = runner(project, version)
    return output, step, "awaiting_approval"
