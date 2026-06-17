"""Agent 6 — Peer Review (REAL, M6).

An adversarial critic. Reads the manuscript + all artifacts, runs the real
`verify_manuscript` tool (citations / reproducibility / ethics), then scores the
paper and gives a publication recommendation grounded in those checks. The LLM
adds qualitative weaknesses; the recommendation is computed from the real signals
so it's defensible.

Returns (AgentOutput, AgentStep, status).
"""
from __future__ import annotations

import json
from typing import Dict, List, Tuple

from .. import llm
from ..models import AgentOutput, AgentStep, MemoryEvent, ResearchProject, ToolCall
from ..tools import verify_manuscript

SYSTEM_PROMPT = (
    "You are the Peer Review agent — a rigorous, adversarial reviewer. Critique the "
    "manuscript for validity, clarity, novelty, and reproducibility. Be skeptical and "
    "specific. Output ONLY JSON: {\"weaknesses\":[str],\"strengths\":[str],"
    "\"summary\":str}."
)


def _selected_novelty(project: ResearchProject) -> float:
    hyp = project.latest_for_stage("hypothesis")
    if not hyp:
        return 0.6
    cands = hyp.data.get("candidates", [])
    if not cands:
        return 0.6
    idx = hyp.data.get("selected_index") or 0
    if idx >= len(cands):
        idx = 0
    return float(cands[idx].get("novelty", 0.6))


def _recommendation(scores: Dict[str, float], v: Dict) -> Tuple[str, str]:
    """Decision rule grounded in the real checks. Adversarial: rarely 'accept'."""
    rigor = sum(scores.values()) / len(scores)
    if not v["reproducible"] or v["citation_rate"] < 0.5:
        return "major", "experiment"
    if rigor >= 0.82:
        return "minor", ""
    if rigor >= 0.62:
        return "major", "experiment"
    return "reject", "hypothesis"


def _fallback_critique(v: Dict, verdict: str) -> Dict:
    weaknesses = [
        "Reported metrics are simulated rather than from a real training run.",
        "Evaluation is limited to a single dataset; external validity is unclear.",
    ]
    if v["citation_rate"] < 1.0:
        weaknesses.append("Some in-text citations do not resolve to the reference list.")
    if verdict == "inconclusive":
        weaknesses.append("The result is inconclusive; statistical power may be low.")
    strengths = [
        "Success criteria and analysis were pre-registered before seeing data.",
        "The analysis is reproducible (fixed seed).",
    ]
    return {"weaknesses": weaknesses, "strengths": strengths,
            "summary": "A methodologically careful but limited study."}


def run_peer_review(
    project: ResearchProject, version: int
) -> Tuple[AgentOutput, AgentStep, str]:
    index = len(project.steps)
    manuscript = project.latest_for_stage("writing")
    review = project.latest_for_stage("lit_review")
    analysis = project.latest_for_stage("analysis")
    plan = project.latest_for_stage("experiment")

    if not (manuscript and review and analysis):
        step = AgentStep(
            project_id=project.id, agent="peer_review", index=index,
            system_prompt=SYSTEM_PROMPT,
            injected_context={"error": "missing manuscript or artifacts"},
            output_schema="PeerReview", plan="Read the manuscript + artifacts.",
            produced_version=version,
        )
        out = AgentOutput(
            agent="peer_review", stage="peer_review", version=version,
            confidence=0.0, mocked=False, produced_from_version=version,
            reasoning_summary="Need a manuscript to review. Run Agent 5 first.",
            data={"needs_input": "Run the Paper Writing agent first."},
        )
        return out, step, "needs_input"

    sections = manuscript.data.get("sections", {})
    sources = review.data.get("sources", [])
    dataset = (plan.data.get("dataset", {}) if plan else {})
    consistency = manuscript.data.get("consistency", {})
    verdict = analysis.data.get("verdict", "inconclusive")

    # ---- Tool: verify the manuscript (real, deterministic) ----
    v = verify_manuscript(sections, sources, analysis.data, consistency, dataset)
    tool_call = ToolCall(
        name="verify_manuscript",
        args={"sections": list(sections.keys()), "n_sources": len(sources)},
        result=v, latency_ms=2, ok=True,
    )

    # ---- Scores grounded in the checks ----
    scores = {
        "validity": round(min(1.0, 0.5 + 0.3 * v["citation_rate"]
                              + (0.2 if v["results_consistent"] else 0.0)), 2),
        "clarity": round(min(1.0, 0.55 + 0.07 * sum(1 for s in sections.values() if s)), 2),
        "novelty": round(_selected_novelty(project), 2),
        "reproducibility": 0.9 if v["reproducible"] else 0.3,
    }
    recommendation, loop_back = _recommendation(scores, v)

    # ---- Qualitative critique (LLM or fallback) ----
    used_llm = False
    in_tok = out_tok = 0
    tps = 0.0
    abstract = sections.get("abstract", "")
    results = sections.get("results", "")
    user_prompt = "\n".join([
        f"Abstract: {abstract}",
        f"Results: {results}",
        f"Verification facts: citations {v['citations_valid']}/{v['citations_cited']} "
        f"valid, reproducible={v['reproducible']}, results_consistent="
        f"{v['results_consistent']}, verdict={verdict}.",
        "",
        "Give your adversarial review as JSON now.",
    ])

    crit: Dict = {}
    if llm.available():
        result = llm.generate(user_prompt, system=SYSTEM_PROMPT, json_mode=True)
        if result.ok:
            try:
                crit = json.loads(result.text)
                used_llm = True
                in_tok, out_tok, tps = (
                    result.input_tokens, result.output_tokens, result.tokens_per_sec)
            except json.JSONDecodeError:
                crit = {}
    if not crit:
        crit = _fallback_critique(v, verdict)

    weaknesses = crit.get("weaknesses") or []
    strengths = crit.get("strengths") or []
    summary = crit.get("summary") or ""

    memory_events = [
        MemoryEvent(tier="working", op="read",
                    detail={"artifacts": ["Manuscript", "AnalysisReport",
                                          "LiteratureReview"]}),
        MemoryEvent(tier="working", op="write",
                    detail={"artifact": "PeerReview", "version": version}),
    ]

    mode = f"Ollama ({llm.OLLAMA_MODEL})" if used_llm else "rule-based fallback (no LLM)"
    step = AgentStep(
        project_id=project.id, agent="peer_review", index=index,
        system_prompt=SYSTEM_PROMPT,
        injected_context={
            "verification": v, "verdict": verdict,
            "synthesis_mode": mode, "prompt_sent": user_prompt,
        },
        tool_schemas=[{
            "name": "verify_manuscript",
            "description": "Verify citations, reproducibility, and ethics of the paper.",
            "parameters": {"sections": "list", "n_sources": "int"},
        }],
        output_schema="PeerReview",
        plan=("1) Read manuscript + artifacts. 2) verify_manuscript "
              "(citations/reproducibility/ethics). 3) Score. 4) Recommend "
              f"(adversarial) via {mode}."),
        tool_calls=[tool_call],
        memory_events=memory_events,
        input_tokens=in_tok, output_tokens=out_tok, tokens_per_sec=tps,
        produced_version=version,
    )
    out = AgentOutput(
        agent="peer_review", stage="peer_review", version=version,
        confidence=round(sum(scores.values()) / len(scores), 2),
        mocked=False, produced_from_version=manuscript.version,
        confidence_breakdown=scores,
        reasoning_summary=(
            f"Verified {v['citations_valid']}/{v['citations_cited']} citations, "
            f"reproducible={v['reproducible']}. Recommendation: "
            f"{recommendation.upper()}"
            + (f" (loop back to {loop_back})" if loop_back else "") + f". [{mode}]"
        ),
        data={
            "scores": scores,
            "recommendation": recommendation,
            "loop_back_to": loop_back or None,
            "weaknesses": weaknesses,
            "strengths": strengths,
            "ethical_concerns": v["ethics_notes"],
            "claim_verification": {
                "passed": v["citations_valid"], "total": v["citations_cited"],
                "rate": v["citation_rate"],
            },
            "reproducibility": "pass" if v["reproducible"] else "fail",
            "summary": summary,
            "synthesis_mode": mode,
        },
    )
    return out, step, "awaiting_approval"
