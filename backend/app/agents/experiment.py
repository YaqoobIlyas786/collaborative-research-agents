"""Agent 3 — Experiment Design (REAL, M3).

Reads the hypothesis the human selected, recommends a real public dataset via
the `recommend_dataset` tool, then designs a rigorous computational experiment
(variables, method, procedure, sample size). Crucially it pre-registers the
**success criteria and analysis plan** — these are frozen before any data is
seen, which is the anti-p-hacking guarantee from ARCHITECTURE.md §5.5.

Returns (AgentOutput, AgentStep, status).
"""
from __future__ import annotations

import json
import time
from typing import Dict, List, Tuple

from .. import llm
from ..models import AgentOutput, AgentStep, MemoryEvent, ResearchProject, ToolCall
from ..tools import recommend_dataset

SYSTEM_PROMPT = (
    "You are the Experiment Design agent in a scientific research pipeline. "
    "Given a hypothesis and a recommended public dataset, design a rigorous, "
    "reproducible computational experiment. PRE-REGISTRATION: the success_criteria "
    "and analysis_plan are frozen BEFORE any data is seen — never reference results. "
    "Output ONLY JSON matching: {\"variables\":{\"independent\":[str],"
    "\"dependent\":[str],\"control\":[str]},\"method\":str,\"procedure\":[str],"
    "\"success_criteria\":[str],\"analysis_plan\":[str],\"sample_size\":number}."
)


def _selected_hypothesis(project: ResearchProject) -> Dict:
    hyp = project.latest_for_stage("hypothesis")
    if hyp is None:
        return {}
    cands = hyp.data.get("candidates", [])
    if not cands:
        return {}
    idx = hyp.data.get("selected_index")
    if idx is None or idx >= len(cands):
        idx = 0
    return cands[idx]


def _build_user_prompt(hypothesis: str, ds: Dict) -> str:
    if ds.get("samples"):
        info = f"Size: {ds['samples']} samples, {ds.get('features')} features."
    else:
        info = f"Popularity: {ds.get('downloads', '?')} downloads, {ds.get('likes', '?')} likes."
    return "\n".join([
        f"Hypothesis: {hypothesis}",
        "",
        f"Recommended dataset: {ds['name']} — {ds['task']}",
        info,
        "",
        "Design the experiment. Remember to pre-register success_criteria and "
        "analysis_plan. Produce the JSON now.",
    ])


def _fallback_plan(hypothesis: str, ds: Dict) -> Dict:
    """Non-LLM templated experiment plan, grounded in the chosen dataset."""
    return {
        "variables": {
            "independent": ["proposed method vs. baseline"],
            "dependent": ["test accuracy", "macro F1"],
            "control": ["train/val/test split", "random seed", "compute budget"],
        },
        "method": (
            f"Train the proposed approach and a standard baseline on {ds['name']} "
            f"({ds['task']}); evaluate on a held-out test set across multiple seeds."
        ),
        "procedure": [
            f"Load {ds['name']} and create a fixed train/val/test split.",
            "Implement a baseline and the proposed method.",
            "Train both with identical budgets over >= 5 random seeds.",
            "Evaluate on the held-out test set.",
            "Aggregate metrics across seeds.",
        ],
        "success_criteria": [
            "Proposed method beats baseline test accuracy by >= 2 points, "
            "statistically significant at p < 0.05.",
        ],
        "analysis_plan": [
            "Paired t-test on per-seed test metrics (proposed vs. baseline).",
            "Report mean +/- std, effect size (Cohen's d), and 95% CI.",
        ],
        "sample_size": ds.get("samples"),
    }


def run_experiment(
    project: ResearchProject, version: int
) -> Tuple[AgentOutput, AgentStep, str]:
    index = len(project.steps)
    cand = _selected_hypothesis(project)

    if not cand:
        step = AgentStep(
            project_id=project.id, agent="experiment", index=index,
            system_prompt=SYSTEM_PROMPT,
            injected_context={"error": "no selected hypothesis"},
            output_schema="ExperimentPlan", plan="Read the selected hypothesis.",
            produced_version=version,
        )
        out = AgentOutput(
            agent="experiment", stage="experiment", version=version,
            confidence=0.0, mocked=False, produced_from_version=version,
            reasoning_summary="No hypothesis selected. Run/select a hypothesis first.",
            data={"needs_input": "Select a hypothesis in Agent 2 first."},
        )
        return out, step, "needs_input"

    statement = cand.get("statement", "")

    # ---- Tool: live Hugging Face dataset search (catalog fallback if offline) ----
    query = project.topic
    t0 = time.time()
    rec = recommend_dataset(query)
    ds_ms = int((time.time() - t0) * 1000)
    ds = rec["dataset"]
    tool_call = ToolCall(
        name="recommend_dataset",
        args={"query": query[:80]},
        result={"dataset": ds["name"], "task": ds["task"], "url": ds["url"],
                "source": rec.get("source"), "downloads": ds.get("downloads"),
                "matched_via": rec.get("query_used"),
                "alternative": rec.get("alternative")},
        latency_ms=ds_ms, ok=True,
    )
    memory_events = [
        MemoryEvent(tier="working", op="read",
                    detail={"artifact": "HypothesisSet", "selected": statement[:60]}),
        MemoryEvent(tier="long_term", op="read",
                    detail={"dataset_catalog_match": ds["name"],
                            "score": rec["match_score"]}),
    ]

    # ---- Generate the plan (LLM or fallback) ----
    user_prompt = _build_user_prompt(statement, ds)
    used_llm = False
    in_tok = out_tok = 0
    tps = 0.0
    plan: Dict = {}

    if llm.available():
        result = llm.generate(user_prompt, system=SYSTEM_PROMPT, json_mode=True)
        if result.ok:
            try:
                plan = json.loads(result.text)
                used_llm = True
                in_tok, out_tok, tps = (
                    result.input_tokens, result.output_tokens, result.tokens_per_sec)
            except json.JSONDecodeError:
                plan = _fallback_plan(statement, ds)
        else:
            plan = _fallback_plan(statement, ds)
    else:
        plan = _fallback_plan(statement, ds)

    # Normalise / guard required fields.
    variables = plan.get("variables") or {}
    method = plan.get("method") or ""
    procedure = plan.get("procedure") or []
    success_criteria = plan.get("success_criteria") or []
    analysis_plan = plan.get("analysis_plan") or []
    sample_size = plan.get("sample_size")

    memory_events.append(MemoryEvent(
        tier="working", op="write",
        detail={"artifact": "ExperimentPlan", "version": version},
    ))

    mode = f"Ollama ({llm.OLLAMA_MODEL})" if used_llm else "templated fallback (no LLM)"
    step = AgentStep(
        project_id=project.id, agent="experiment", index=index,
        system_prompt=SYSTEM_PROMPT,
        injected_context={
            "selected_hypothesis": statement,
            "dataset": f"{ds['name']} — {ds['task']}",
            "synthesis_mode": mode,
            "prompt_sent": user_prompt,
        },
        tool_schemas=[{
            "name": "recommend_dataset",
            "description": "Recommend a real public dataset for the hypothesis.",
            "parameters": {"query": "str"},
        }],
        output_schema="ExperimentPlan",
        plan=(f"1) Read selected hypothesis. 2) recommend_dataset -> {ds['name']}. "
              f"3) Design experiment via {mode}. 4) Freeze success criteria "
              "(pre-registration)."),
        tool_calls=[tool_call],
        memory_events=memory_events,
        input_tokens=in_tok, output_tokens=out_tok, tokens_per_sec=tps,
        produced_version=version,
    )
    out = AgentOutput(
        agent="experiment", stage="experiment", version=version,
        confidence=0.7 if rec["matched"] else 0.55,
        mocked=False, produced_from_version=version,
        confidence_breakdown={
            "dataset_match": 1.0 if rec["matched"] else 0.4,
            "plan_completeness": min(1.0, (len(procedure) + len(success_criteria)) / 6),
        },
        reasoning_summary=(
            f"Picked {ds['name']} via {rec.get('source')}; designed a computational "
            f"experiment for the selected hypothesis via {mode}. Success criteria + "
            "analysis plan are frozen (pre-registration)."
        ),
        data={
            "selected_hypothesis": statement,
            "dataset": ds,
            "dataset_source": rec.get("source"),
            "variables": variables,
            "method": method,
            "procedure": procedure,
            "success_criteria": success_criteria,
            "analysis_plan": analysis_plan,
            "sample_size": sample_size,
            "frozen": True,                 # pre-registration marker
            "synthesis_mode": mode,
        },
    )
    return out, step, "awaiting_approval"
