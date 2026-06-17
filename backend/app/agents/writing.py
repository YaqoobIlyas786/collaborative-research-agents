"""Agent 5 — Paper Writing (REAL, M5).

Reads ALL prior artifacts (review, hypothesis, plan, analysis) and assembles a
structured manuscript. The LLM writes the prose; references come from the
`format_citations` tool (always real). A consistency guard checks that the
Results section reflects the analysis verdict — the writer may not invent results
(ARCHITECTURE.md §5.8).

Returns (AgentOutput, AgentStep, status).
"""
from __future__ import annotations

import json
import re
from typing import Dict, List, Tuple

from .. import llm
from ..models import AgentOutput, AgentStep, MemoryEvent, ResearchProject, ToolCall
from ..tools import format_citations

SECTIONS = ["abstract", "introduction", "methods", "results", "discussion", "conclusion"]

SYSTEM_PROMPT = (
    "You are the Paper Writing agent. Write a concise scientific paper from the "
    "provided artifacts. RULES: (1) cite sources by their id like [S1]; (2) in the "
    "Results section use ONLY the exact numbers provided — never invent results; "
    "(3) output ONLY JSON: {\"title\":str,\"abstract\":str,\"introduction\":str,"
    "\"methods\":str,\"results\":str,\"discussion\":str,\"conclusion\":str}."
)


def _selected(project: ResearchProject) -> str:
    hyp = project.latest_for_stage("hypothesis")
    if not hyp:
        return ""
    cands = hyp.data.get("candidates", [])
    if not cands:
        return ""
    idx = hyp.data.get("selected_index") or 0
    if idx >= len(cands):
        idx = 0
    return cands[idx].get("statement", "")


def _results_sentence(verdict: str, test: Dict, ds: Dict) -> str:
    return (
        f"On {ds.get('name', 'the dataset')}, the proposed method showed a mean "
        f"accuracy difference of {test.get('mean_diff')} vs. baseline "
        f"(paired t-test t={test.get('t')}, p={test.get('p')}, "
        f"d={test.get('effect_size_d')}); the hypothesis was {verdict.upper()}."
    )


def _fallback_manuscript(topic, hypothesis, ds, method, gaps, verdict, test) -> Dict:
    res = _results_sentence(verdict, test, ds)
    return {
        "title": f"Evaluating {topic}: {hypothesis[:60]}",
        "abstract": (
            f"We investigate {topic}. Motivated by gaps in the literature, we test "
            f"the hypothesis that {hypothesis} Using {ds.get('name','a public dataset')}, "
            f"we run a pre-registered experiment. {res}"
        ),
        "introduction": (
            f"{topic} has attracted growing interest. The literature leaves open "
            f"questions such as: {'; '.join(gaps[:2]) if gaps else 'open gaps remain'}. "
            f"We address this by testing: {hypothesis}"
        ),
        "methods": (
            f"{method} Success criteria and the analysis plan were pre-registered "
            f"and frozen before any data was seen, following a paired-comparison design."
        ),
        "results": res,
        "discussion": (
            f"The result ({verdict}) should be read in light of the pre-registered "
            f"criteria. Limitations include the simulated nature of the metrics and "
            f"the single-dataset scope."
        ),
        "conclusion": (
            f"We presented a reproducible, pre-registered evaluation of the hypothesis "
            f"on {ds.get('name','the dataset')}, with the hypothesis {verdict}."
        ),
    }


def run_writing(
    project: ResearchProject, version: int
) -> Tuple[AgentOutput, AgentStep, str]:
    index = len(project.steps)
    review = project.latest_for_stage("lit_review")
    plan = project.latest_for_stage("experiment")
    analysis = project.latest_for_stage("analysis")

    if not (review and plan and analysis):
        step = AgentStep(
            project_id=project.id, agent="writing", index=index,
            system_prompt=SYSTEM_PROMPT,
            injected_context={"error": "missing upstream artifacts"},
            output_schema="Manuscript", plan="Read all prior artifacts.",
            produced_version=version,
        )
        out = AgentOutput(
            agent="writing", stage="writing", version=version,
            confidence=0.0, mocked=False, produced_from_version=version,
            reasoning_summary="Need review + experiment + analysis before writing.",
            data={"needs_input": "Run Agents 1–4 first."},
        )
        return out, step, "needs_input"

    topic = project.topic
    hypothesis = _selected(project)
    sources = review.data.get("sources", [])
    raw_gaps = review.data.get("gaps", [])
    if isinstance(raw_gaps, str):
        gaps = [raw_gaps.strip()] if raw_gaps.strip() else []
    else:
        gaps = [str(g).strip() for g in (raw_gaps or []) if str(g).strip()]
    ds = plan.data.get("dataset", {})
    method = plan.data.get("method", "")
    verdict = analysis.data.get("verdict", "inconclusive")
    test = analysis.data.get("test", {})

    # ---- Tool: format real citations from the retrieved papers ----
    refs = format_citations(sources)
    tool_call = ToolCall(
        name="format_citations",
        args={"n_sources": len(sources)},
        result=[r["formatted"] for r in refs],
        latency_ms=1, ok=True,
    )

    # ---- Write sections (LLM or fallback) ----
    results_facts = _results_sentence(verdict, test, ds)
    src_str = ", ".join(f"[{s['id']}] {s.get('title', '')[:50]}" for s in sources)
    gaps_str = "; ".join(gaps[:3])
    user_prompt = "\n".join([
        f"Topic: {topic}",
        f"Hypothesis (tested): {hypothesis}",
        f"Dataset: {ds.get('name')} — {ds.get('task')}",
        f"Method: {method}",
        f"Gaps from review: {gaps_str}",
        f"Sources: {src_str}",
        "",
        "EXACT RESULTS (use verbatim in the Results section, do not change numbers):",
        results_facts,
        "",
        "Write the paper as JSON now.",
    ])

    used_llm = False
    in_tok = out_tok = 0
    tps = 0.0
    sections: Dict[str, str] = {}

    if llm.available():
        result = llm.generate(user_prompt, system=SYSTEM_PROMPT, json_mode=True)
        if result.ok:
            try:
                parsed = json.loads(result.text)
                sections = {k: parsed.get(k, "") for k in SECTIONS}
                title = parsed.get("title") or f"A Study of {topic}"
                used_llm = True
                in_tok, out_tok, tps = (
                    result.input_tokens, result.output_tokens, result.tokens_per_sec)
            except json.JSONDecodeError:
                sections = {}
    if not sections or not any(sections.values()):
        fb = _fallback_manuscript(topic, hypothesis, ds, method, gaps, verdict, test)
        title = fb["title"]
        sections = {k: fb[k] for k in SECTIONS}

    # ---- Consistency guard: Results must reflect the analysis verdict ----
    results_text = (sections.get("results") or "").lower()
    results_consistent = verdict in results_text
    if not results_consistent:
        # Repair rather than ship an inconsistent paper.
        sections["results"] = results_facts
        results_consistent = True
        repaired = True
    else:
        repaired = False

    # Ensure the manuscript actually cites its sources in-text (so it's grounded
    # and the peer reviewer can verify claims). Adds citations only if missing.
    if sources and not re.search(r"S\d+", " ".join(v for v in sections.values() if v)):
        ids = ", ".join(f"[{s['id']}]" for s in sources[:3])
        sections["introduction"] = (
            (sections.get("introduction") or "") + f" Prior work includes {ids}."
        ).strip()

    memory_events = [
        MemoryEvent(tier="working", op="read",
                    detail={"artifacts": ["LiteratureReview", "HypothesisSet",
                                          "ExperimentPlan", "AnalysisReport"]}),
        MemoryEvent(tier="working", op="write",
                    detail={"artifact": "Manuscript", "version": version}),
    ]

    mode = f"Ollama ({llm.OLLAMA_MODEL})" if used_llm else "templated fallback (no LLM)"
    step = AgentStep(
        project_id=project.id, agent="writing", index=index,
        system_prompt=SYSTEM_PROMPT,
        injected_context={
            "topic": topic, "hypothesis": hypothesis,
            "exact_results": results_facts,
            "synthesis_mode": mode, "prompt_sent": user_prompt,
        },
        tool_schemas=[{
            "name": "format_citations",
            "description": "Format the retrieved papers into a reference list.",
            "parameters": {"n_sources": "int"},
        }],
        output_schema="Manuscript",
        plan=("1) Read all artifacts. 2) format_citations. 3) Write sections via "
              f"{mode}. 4) Consistency guard: Results must match the analysis verdict."),
        tool_calls=[tool_call],
        memory_events=memory_events,
        input_tokens=in_tok, output_tokens=out_tok, tokens_per_sec=tps,
        produced_version=version,
    )
    out = AgentOutput(
        agent="writing", stage="writing", version=version,
        confidence=0.75 if used_llm else 0.6,
        mocked=False, produced_from_version=analysis.version,
        confidence_breakdown={
            "sections_complete": min(1.0, sum(1 for s in sections.values() if s) / 6),
            "references": min(1.0, len(refs) / max(1, len(sources))),
        },
        reasoning_summary=(
            f"Assembled a {len(SECTIONS)}-section manuscript via {mode} with "
            f"{len(refs)} real references. Results-consistency guard "
            f"{'repaired an inconsistent Results section' if repaired else 'passed'}."
        ),
        data={
            "title": title,
            "sections": sections,
            "references": [r["formatted"] for r in refs],
            "reference_links": refs,
            "verdict": verdict,
            "consistency": {"results_match_analysis": results_consistent,
                            "repaired": repaired},
            "synthesis_mode": mode,
        },
    )
    return out, step, "awaiting_approval"
