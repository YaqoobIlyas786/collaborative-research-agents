"""Core data models for the CSRA blackboard (M0 spine).

Written for Python 3.9 + Pydantic v2 — uses typing generics (List/Dict/Optional)
rather than 3.10+ `X | None` syntax so it runs on the target environment.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

# ---- Enumerations (kept as plain strings for easy JSON + DB storage) ----

# The agent that owns each pipeline stage.
AGENT_NAMES = [
    "literature_review",
    "hypothesis",
    "experiment",
    "analysis",
    "writing",
    "peer_review",
]

# Pipeline stages, in order. `created` is the initial state, `done` terminal.
STAGE_ORDER = [
    "lit_review",
    "hypothesis",
    "experiment",
    "analysis",
    "writing",
    "peer_review",
]

# Which agent runs at each stage.
STAGE_TO_AGENT = {
    "lit_review": "literature_review",
    "hypothesis": "hypothesis",
    "experiment": "experiment",
    "analysis": "analysis",
    "writing": "writing",
    "peer_review": "peer_review",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return uuid4().hex[:12]


# ---- Glass-box trace (ARCHITECTURE.md §6 / §7) ----


class ToolCall(BaseModel):
    name: str
    args: Dict[str, Any] = Field(default_factory=dict)
    result: Any = None
    latency_ms: int = 0
    ok: bool = True
    error: Optional[str] = None


class MemoryEvent(BaseModel):
    tier: str            # "short_term" | "working" | "long_term"
    op: str              # "read" | "write"
    detail: Dict[str, Any] = Field(default_factory=dict)


class AgentStep(BaseModel):
    """One fully-inspectable pass of the agent loop (ARCHITECTURE.md §6.1)."""
    id: str = Field(default_factory=_new_id)
    project_id: str
    agent: str
    index: int
    system_prompt: str = ""
    injected_context: Dict[str, Any] = Field(default_factory=dict)
    tool_schemas: List[Dict[str, Any]] = Field(default_factory=list)
    output_schema: str = ""
    plan: str = ""
    tool_calls: List[ToolCall] = Field(default_factory=list)
    memory_events: List[MemoryEvent] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    tokens_per_sec: float = 0.0
    cost_usd: float = 0.0           # 0.0 for local Ollama (M0 is mocked anyway)
    produced_version: Optional[int] = None
    timestamp: datetime = Field(default_factory=_now)


# ---- Artifacts (the things agents produce) ----


class AgentOutput(BaseModel):
    """Base artifact written to the blackboard by an agent.

    For the M0 spine the artifact body lives in `data` (a free-form dict) so we
    don't need a strict schema per agent yet — M1 will replace this with the
    typed LiteratureReview / HypothesisSet models from §7.
    """
    agent: str
    stage: str
    version: int
    confidence: float = 0.0
    confidence_breakdown: Dict[str, float] = Field(default_factory=dict)
    reasoning_summary: str = ""
    produced_from_version: int = 0
    data: Dict[str, Any] = Field(default_factory=dict)
    mocked: bool = True             # flips to False when a real agent lands
    created_at: datetime = Field(default_factory=_now)


# ---- Human checkpoint decisions ----


class Checkpoint(BaseModel):
    stage: str
    action: str                     # "approve" | "reject" | "select"
    note: str = ""
    selected_index: Optional[int] = None
    at: datetime = Field(default_factory=_now)


# ---- The blackboard: one Research Project ----


class ResearchProject(BaseModel):
    id: str = Field(default_factory=_new_id)
    topic: str
    num_papers: int = 5             # how many papers Agent 1 should retrieve/cite
    stage: str = "lit_review"
    status: str = "pending"         # pending|running|awaiting_approval|failed|needs_input
    versions: List[AgentOutput] = Field(default_factory=list)
    checkpoints: List[Checkpoint] = Field(default_factory=list)
    steps: List[AgentStep] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)

    # Convenience: the latest artifact produced for the current stage, if any.
    def latest_for_stage(self, stage: str) -> Optional[AgentOutput]:
        for out in reversed(self.versions):
            if out.stage == stage:
                return out
        return None


# ---- API request bodies ----


class CreateProjectRequest(BaseModel):
    topic: str
    num_papers: int = 5


class CheckpointRequest(BaseModel):
    action: str                     # "approve" | "reject" | "select"
    note: str = ""
    selected_index: Optional[int] = None
