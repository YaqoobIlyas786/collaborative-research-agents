// Mirrors the backend Pydantic models (backend/app/models.py).

export interface ToolCall {
  name: string;
  args: Record<string, unknown>;
  result: unknown;
  latency_ms: number;
  ok: boolean;
  error: string | null;
}

export interface MemoryEvent {
  tier: string;
  op: string;
  detail: Record<string, unknown>;
}

export interface AgentStep {
  id: string;
  project_id: string;
  agent: string;
  index: number;
  system_prompt: string;
  injected_context: Record<string, unknown>;
  tool_schemas: Record<string, unknown>[];
  output_schema: string;
  plan: string;
  tool_calls: ToolCall[];
  memory_events: MemoryEvent[];
  input_tokens: number;
  output_tokens: number;
  tokens_per_sec: number;
  cost_usd: number;
  produced_version: number | null;
  timestamp: string;
}

export interface AgentOutput {
  agent: string;
  stage: string;
  version: number;
  confidence: number;
  confidence_breakdown: Record<string, number>;
  reasoning_summary: string;
  produced_from_version: number;
  data: Record<string, any>;
  mocked: boolean;
  created_at: string;
}

export interface Checkpoint {
  stage: string;
  action: string;
  note: string;
  selected_index: number | null;
  at: string;
}

export interface ResearchProject {
  id: string;
  topic: string;
  num_papers: number;
  stage: string;
  status: string;
  versions: AgentOutput[];
  checkpoints: Checkpoint[];
  steps: AgentStep[];
  created_at: string;
  updated_at: string;
}

export const STAGES = [
  "lit_review",
  "hypothesis",
  "experiment",
  "analysis",
  "writing",
  "peer_review",
] as const;

export const STAGE_LABELS: Record<string, string> = {
  lit_review: "1 · Literature Review",
  hypothesis: "2 · Hypothesis",
  experiment: "3 · Experiment",
  analysis: "4 · Data Analysis",
  writing: "5 · Paper Writing",
  peer_review: "6 · Peer Review",
  done: "Done",
};

// Which agents are real vs stubbed in the MVP (see BUILD_SCOPE.md).
export const REAL_STAGES = new Set([
  "lit_review",
  "hypothesis",
  "experiment",
  "analysis",
  "writing",
  "peer_review",
]);
