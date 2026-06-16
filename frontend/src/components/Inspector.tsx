import { useEffect, useState } from "react";
import type { AgentStep } from "../types";

interface Props {
  steps: AgentStep[];
}

type Tab = "prompt" | "plan" | "tools" | "memory" | "output" | "tokens";
const TABS: Tab[] = ["prompt", "plan", "tools", "memory", "output", "tokens"];

function pretty(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

export function Inspector({ steps }: Props) {
  // The "timeline scrubber": pick which AgentStep to inspect.
  const [stepIdx, setStepIdx] = useState<number>(0);
  const [tab, setTab] = useState<Tab>("prompt");

  // Auto-follow the newest step as the run progresses.
  useEffect(() => {
    setStepIdx(Math.max(0, steps.length - 1));
  }, [steps.length]);

  if (steps.length === 0) {
    return (
      <div className="inspector inspector--empty">
        <h2>Inspector</h2>
        <p className="muted">
          No agent steps yet. Click <b>Run stage</b> to execute the current
          agent — its full trace will appear here.
        </p>
      </div>
    );
  }

  // Clamp into range so we never index out of bounds (prevents a blank-screen crash).
  const lastIdx = steps.length - 1;
  const idx = stepIdx < 0 || stepIdx > lastIdx ? lastIdx : stepIdx;
  const step = steps[idx];

  return (
    <div className="inspector">
      <div className="inspector__head">
        <h2>Inspector — glass-box trace</h2>
        <div className="scrubber">
          <span className="muted">step</span>
          <input
            type="range"
            min={0}
            max={steps.length - 1}
            value={idx}
            onChange={(e) => setStepIdx(Number(e.target.value))}
          />
          <span className="muted">
            {idx + 1}/{steps.length} · {step.agent}
          </span>
        </div>
      </div>

      <div className="tabs">
        {TABS.map((t) => (
          <button
            key={t}
            className={"tab" + (t === tab ? " tab--active" : "")}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>

      <div className="tabpanel">
        {tab === "prompt" && (
          <>
            <h3>System prompt</h3>
            <pre>{step.system_prompt}</pre>
            <h3>Injected context (data passed in)</h3>
            <pre>{pretty(step.injected_context)}</pre>
            <h3>Output contract</h3>
            <pre>{step.output_schema}</pre>
          </>
        )}

        {tab === "plan" && (
          <>
            <h3>Plan / reasoning summary</h3>
            <pre>{step.plan || "(none)"}</pre>
          </>
        )}

        {tab === "tools" && (
          <>
            <h3>Tool schemas offered</h3>
            <pre>{pretty(step.tool_schemas)}</pre>
            <h3>Tool calls made</h3>
            {step.tool_calls.length === 0 ? (
              <p className="muted">No tool calls in this step.</p>
            ) : (
              step.tool_calls.map((tc, i) => (
                <div key={i} className="toolcall">
                  <div className="toolcall__name">
                    {tc.name}({pretty(tc.args)}) · {tc.latency_ms}ms ·{" "}
                    {tc.ok ? "ok" : "ERROR"}
                  </div>
                  <pre>{pretty(tc.result)}</pre>
                </div>
              ))
            )}
          </>
        )}

        {tab === "memory" && (
          <>
            <h3>Memory events</h3>
            {step.memory_events.map((m, i) => (
              <div key={i} className="memevent">
                <span className={"badge badge--" + m.tier}>{m.tier}</span>
                <span className="badge">{m.op}</span>
                <pre>{pretty(m.detail)}</pre>
              </div>
            ))}
          </>
        )}

        {tab === "output" && (
          <>
            <h3>Produced artifact version {step.produced_version}</h3>
            <p className="muted">
              (Full artifact body is shown in the Document panel.)
            </p>
          </>
        )}

        {tab === "tokens" && (
          <>
            <h3>Token & performance accounting</h3>
            <table className="kv">
              <tbody>
                <tr><td>input tokens</td><td>{step.input_tokens}</td></tr>
                <tr><td>output tokens</td><td>{step.output_tokens}</td></tr>
                <tr><td>tokens / sec</td><td>{step.tokens_per_sec}</td></tr>
                <tr><td>cost (USD)</td><td>${step.cost_usd.toFixed(2)} (local = free)</td></tr>
              </tbody>
            </table>
          </>
        )}
      </div>
    </div>
  );
}
