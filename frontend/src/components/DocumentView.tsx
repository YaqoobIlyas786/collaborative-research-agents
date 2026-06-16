import type { AgentOutput } from "../types";
import { STAGE_LABELS } from "../types";

interface Props {
  output: AgentOutput | null;
}

export function DocumentView({ output }: Props) {
  if (!output) {
    return (
      <div className="doc doc--empty">
        <h2>Document</h2>
        <p className="muted">The current stage's artifact will render here.</p>
      </div>
    );
  }

  const d = output.data || {};
  return (
    <div className="doc">
      <div className="doc__head">
        <h2>{STAGE_LABELS[output.stage] || output.stage}</h2>
        <span className="confidence">
          confidence {Math.round(output.confidence * 100)}%
        </span>
      </div>

      {output.reasoning_summary && (
        <p className="reasoning">{output.reasoning_summary}</p>
      )}

      {d.synthesis_mode && (
        <p className="mode">
          synthesis: <b>{d.synthesis_mode}</b>
          {typeof d.dropped_claims === "number" &&
            ` · grounding dropped ${d.dropped_claims} claim(s)`}
        </p>
      )}

      {(d.error || d.needs_input) && (
        <p className="banner">{d.error || d.needs_input}</p>
      )}

      {/* Literature Review shape */}
      {Array.isArray(d.synthesis) && (
        <section>
          <h3>Synthesis</h3>
          <ul>
            {d.synthesis.map((c: any, i: number) => (
              <li key={i}>
                {c.text}{" "}
                {(c.source_ids || []).map((s: string) => (
                  <span key={s} className="cite">{s}</span>
                ))}
              </li>
            ))}
          </ul>
        </section>
      )}
      {Array.isArray(d.gaps) && (
        <section>
          <h3>Gaps</h3>
          <ul>{d.gaps.map((g: string, i: number) => <li key={i}>{g}</li>)}</ul>
        </section>
      )}

      {/* Hypothesis shape */}
      {Array.isArray(d.candidates) && (
        <section>
          <h3>Candidate hypotheses</h3>
          <ol>
            {d.candidates.map((h: any, i: number) => (
              <li key={i}>
                <b>{h.statement}</b>
                <div className="muted">
                  novelty {h.novelty} · testability {h.testability} · supports{" "}
                  {(h.supporting_ids || []).join(", ")}
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}

      {/* Stub shape */}
      {d.placeholder && (
        <p className="muted">{d.note}</p>
      )}

      {Array.isArray(d.sources) && d.sources.length > 0 && (
        <section>
          <h3>Sources ({d.sources.length} real arXiv papers)</h3>
          <ul className="sources">
            {d.sources.map((s: any) => (
              <li key={s.id}>
                <span className="cite">{s.id}</span>{" "}
                {s.url ? (
                  <a href={s.url} target="_blank" rel="noopener noreferrer">
                    {s.title}
                  </a>
                ) : (
                  s.title
                )}{" "}
                <span className="muted">
                  ({s.year}
                  {s.arxiv_id ? ` · arXiv:${s.arxiv_id}` : ""})
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
