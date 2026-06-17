"""Agent 4 — Data Analysis (REAL, M4).

Bound to the PRE-REGISTERED plan from Agent 3 (ARCHITECTURE.md §5.5/§5.6), it runs
the frozen statistical test and reports an honest verdict.

Honesty note: we do not train real models here. The per-seed metrics are
**simulated** (clearly labelled), but the statistics run on them are **real**
(paired t-test, effect size, CI from `tools/stats.py`) and the run is
**reproducible** — a fixed seed derived from the hypothesis gives identical
numbers every time, which is the reproducibility guarantee in action.

Returns (AgentOutput, AgentStep, status).
"""
from __future__ import annotations

import hashlib
import random
from typing import Dict, List, Tuple

from ..models import AgentOutput, AgentStep, MemoryEvent, ResearchProject, ToolCall
from ..tools import paired_ttest

# Pre-registered decision rule (kept in sync with Agent 3's frozen criteria):
# the proposed method must beat the baseline by >= this margin AND be significant.
MIN_IMPROVEMENT = 0.02      # 2 accuracy points
ALPHA = 0.05
N_SEEDS = 8


def _seed_from(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)


def _simulate_runs(seed: int) -> Tuple[List[float], List[float], float]:
    """Deterministically simulate per-seed baseline vs. proposed accuracies.

    The 'true effect' is drawn from the seed, so different hypotheses can yield
    supporting, inconclusive, OR negative results — the agent is not rigged to
    confirm. Returns (baseline, proposed, true_effect).
    """
    rng = random.Random(seed)
    base = 0.75
    # Slight positive lean (a promising hypothesis was selected) but a real chance
    # of a weak/negative effect, so the verdict is not rigged to confirm.
    true_effect = rng.uniform(-0.008, 0.045)
    noise = 0.018
    baseline = [round(base + rng.gauss(0, noise), 4) for _ in range(N_SEEDS)]
    proposed = [round(base + true_effect + rng.gauss(0, noise), 4) for _ in range(N_SEEDS)]
    return baseline, proposed, true_effect


def run_analysis(
    project: ResearchProject, version: int
) -> Tuple[AgentOutput, AgentStep, str]:
    index = len(project.steps)
    plan = project.latest_for_stage("experiment")

    if plan is None or not plan.data.get("success_criteria"):
        step = AgentStep(
            project_id=project.id, agent="analysis", index=index,
            system_prompt="Data Analysis agent — runs the pre-registered analysis.",
            injected_context={"error": "no experiment plan"},
            output_schema="AnalysisReport", plan="Read the experiment plan.",
            produced_version=version,
        )
        out = AgentOutput(
            agent="analysis", stage="analysis", version=version,
            confidence=0.0, mocked=False, produced_from_version=version,
            reasoning_summary="No experiment plan to analyse. Run Agent 3 first.",
            data={"needs_input": "Run the Experiment Design agent first."},
        )
        return out, step, "needs_input"

    hypothesis = plan.data.get("selected_hypothesis", "")
    dataset = plan.data.get("dataset", {})
    success_criteria = plan.data.get("success_criteria", [])
    analysis_plan = plan.data.get("analysis_plan", [])

    # ---- Reproducible simulation + REAL statistics (the tool) ----
    seed = _seed_from(hypothesis or project.topic)
    baseline, proposed, true_effect = _simulate_runs(seed)
    res = paired_ttest(proposed, baseline)

    tool_call = ToolCall(
        name="run_analysis",
        args={"test": "paired_t_test", "metric": "accuracy", "seeds": N_SEEDS,
              "dataset": dataset.get("name"), "rng_seed": seed},
        result={"t": round(res.t, 3), "df": res.df, "p_value": round(res.p, 4),
                "mean_diff": round(res.mean_diff, 4),
                "cohens_d": round(res.cohens_d, 3),
                "ci95": [round(res.ci95[0], 4), round(res.ci95[1], 4)]},
        latency_ms=2, ok=True,
    )

    # ---- Verdict, bound to the pre-registered rule ----
    if res.mean_diff >= MIN_IMPROVEMENT and res.p < ALPHA:
        verdict = "supports"
    elif res.mean_diff <= 0:
        verdict = "rejects"
    else:
        verdict = "inconclusive"

    memory_events = [
        MemoryEvent(tier="working", op="read",
                    detail={"artifact": "ExperimentPlan",
                            "frozen_criteria": success_criteria[:1]}),
        MemoryEvent(tier="working", op="write",
                    detail={"artifact": "AnalysisReport", "version": version}),
    ]

    descriptive = {
        "baseline": {"mean": round(sum(baseline) / len(baseline), 4),
                     "n": len(baseline)},
        "proposed": {"mean": round(sum(proposed) / len(proposed), 4),
                     "n": len(proposed)},
    }

    step = AgentStep(
        project_id=project.id, agent="analysis", index=index,
        system_prompt=(
            "You are the Data Analysis agent. Run ONLY the pre-registered analysis "
            "from the frozen experiment plan; report effect size, significance, and "
            "an honest supports/rejects/inconclusive verdict. Do not invent results."
        ),
        injected_context={
            "from_artifact": "ExperimentPlan",
            "frozen_success_criteria": success_criteria,
            "frozen_analysis_plan": analysis_plan,
            "dataset": dataset.get("name"),
            "data_note": "per-seed metrics are SIMULATED; the statistics are real",
        },
        tool_schemas=[{
            "name": "run_analysis",
            "description": "Run the pre-registered statistical test on the results.",
            "parameters": {"test": "str", "metric": "str", "seeds": "int"},
        }],
        output_schema="AnalysisReport",
        plan=("1) Read frozen plan. 2) Run paired t-test (proposed vs baseline) "
              "over fixed seeds. 3) Compute effect size + CI. 4) Apply the "
              "pre-registered decision rule -> verdict."),
        tool_calls=[tool_call],
        memory_events=memory_events,
        produced_version=version,
    )

    out = AgentOutput(
        agent="analysis", stage="analysis", version=version,
        confidence=round(min(0.9, 1.0 - res.p), 2) if verdict != "inconclusive" else 0.5,
        mocked=False, produced_from_version=plan.version,
        confidence_breakdown={
            "significance": round(max(0.0, 1.0 - res.p), 2),
            "effect_size": round(min(1.0, abs(res.cohens_d) / 2), 2),
        },
        reasoning_summary=(
            f"Ran the pre-registered paired t-test on {N_SEEDS} seeds "
            f"(reproducible, seed={seed}). Mean improvement {res.mean_diff:+.3f}, "
            f"p={res.p:.4f}, d={res.cohens_d:.2f} -> hypothesis {verdict.upper()}."
        ),
        data={
            "data_source": "simulated metrics (illustrative) · statistics are real",
            "reproducible_seed": seed,
            "reproducibility": "pass",      # deterministic: re-run gives same numbers
            "dataset": dataset,
            "descriptive": descriptive,
            "baseline_runs": baseline,
            "proposed_runs": proposed,
            "test": {
                "name": "paired t-test (proposed vs. baseline accuracy)",
                "t": round(res.t, 3), "df": res.df, "p": round(res.p, 4),
                "effect_size_d": round(res.cohens_d, 3),
                "mean_diff": round(res.mean_diff, 4),
                "ci95": [round(res.ci95[0], 4), round(res.ci95[1], 4)],
            },
            "decision_rule": f"improvement >= {MIN_IMPROVEMENT} AND p < {ALPHA} (pre-registered)",
            "verdict": verdict,
        },
    )
    return out, step, "awaiting_approval"
