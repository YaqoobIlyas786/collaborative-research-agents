"""The orchestrator: an explicit state machine over the pipeline (ARCHITECTURE.md §4).

M0 rules:
  - The orchestrator never auto-advances past a checkpoint.
  - `advance` runs the (mocked) agent for the current stage, then parks at
    `awaiting_approval`.
  - `checkpoint` applies a human decision (approve / reject / select) and, on
    approval, moves to the next stage.
"""
from __future__ import annotations

from typing import Optional, Tuple

from .agents import run_agent_for_stage
from .models import (
    STAGE_ORDER,
    Checkpoint,
    ResearchProject,
    _now,
)


def next_stage(stage: str) -> Optional[str]:
    """Return the stage after `stage`, or None if it's the last."""
    if stage not in STAGE_ORDER:
        return None
    i = STAGE_ORDER.index(stage)
    if i + 1 < len(STAGE_ORDER):
        return STAGE_ORDER[i + 1]
    return None


def can_advance(project: ResearchProject) -> bool:
    # Allow (re)running from pending and from the recoverable failure states.
    return (
        project.status in ("pending", "failed", "needs_input")
        and project.stage in STAGE_ORDER
    )


def advance(project: ResearchProject) -> ResearchProject:
    """Run the current stage's agent and park at a checkpoint."""
    if not can_advance(project):
        raise ValueError(
            f"Cannot advance: stage={project.stage} status={project.status}"
        )

    project.status = "running"
    project.updated_at = _now()

    # Run the agent for this stage. Agent 1 is real (arXiv + Ollama); the rest
    # are mocked. The agent reports the resulting status (e.g. it may fail or
    # need human input).
    output, step, status = run_agent_for_stage(project, project.stage)

    project.versions.append(output)
    project.steps.append(step)
    project.status = status
    project.updated_at = _now()
    return project


def apply_checkpoint(
    project: ResearchProject,
    action: str,
    note: str = "",
    selected_index: Optional[int] = None,
) -> ResearchProject:
    """Apply a human decision at the current checkpoint."""
    if project.status != "awaiting_approval":
        raise ValueError(
            f"No checkpoint pending: status={project.status}"
        )

    project.checkpoints.append(
        Checkpoint(
            stage=project.stage,
            action=action,
            note=note,
            selected_index=selected_index,
        )
    )

    if action == "reject":
        # Send the stage back to be re-run.
        project.status = "pending"
    elif action in ("approve", "select"):
        # Record a selection on the artifact if provided (e.g. hypothesis pick).
        if selected_index is not None:
            latest = project.latest_for_stage(project.stage)
            if latest is not None:
                latest.data["selected_index"] = selected_index
        nxt = next_stage(project.stage)
        if nxt is None:
            project.stage = "done"
            project.status = "done"
        else:
            project.stage = nxt
            project.status = "pending"
    else:
        raise ValueError(f"Unknown checkpoint action: {action}")

    project.updated_at = _now()
    return project
