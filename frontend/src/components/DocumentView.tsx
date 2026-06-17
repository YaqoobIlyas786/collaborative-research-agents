import type { AgentOutput } from "../types";
import { STAGE_LABELS } from "../types";

interface Props {
  output: AgentOutput | null;
}

// Tiny inline bar chart comparing baseline vs. proposed mean accuracy.
function MeansBar({ baseline, proposed }: { baseline: number; proposed: number }) {
  const max = Math.max(baseline, proposed, 0.0001);
  const pct = (v: number) => `${(v / max) * 100}%`;
  const row = (label: string, v: number, cls: string) => (
    <div className="bar__row">
      <span className="bar__label">{label}</span>
      <div className="bar__track">
        <div className={"bar__fill " + cls} style={{ width: pct(v) }} />
      </div>
      <span className="bar__val">{v.toFixed(3)}</span>
    </div>
  );
  return (
    <div className="bars">
      {row("baseline", baseline, "bar__fill--base")}
      {row("proposed", proposed, "bar__fill--prop")}
    </div>
  );
}

// Assemble the manuscript into a Markdown document and trigger a browser
// download. Works fully client-side from the artifact already in memory.
function downloadManuscript(d: any) {
  const order = ["abstract", "introduction", "methods", "results", "discussion", "conclusion"];
  const title = d.title || "Research Paper";
  const lines: string[] = [`# ${title}`, ""];
  for (const sec of order) {
    if (d.sections?.[sec]) {
      lines.push(`## ${sec.charAt(0).toUpperCase() + sec.slice(1)}`, "", d.sections[sec], "");
    }
  }
  if (Array.isArray(d.reference_links) && d.reference_links.length > 0) {
    lines.push("## References", "");
    d.reference_links.forEach((r: any, i: number) => {
      lines.push(`${i + 1}. ${r.formatted}${r.url ? ` ${r.url}` : ""}`);
    });
    lines.push("");
  }
  const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${title.replace(/[^\w\d-]+/g, "_").slice(0, 60) || "paper"}.md`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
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

      {/* Experiment plan shape */}
      {d.variables && (
        <>
          {d.dataset && (
            <section>
              <h3>Dataset</h3>
              <p>
                <a href={d.dataset.url} target="_blank" rel="noopener noreferrer">
                  {d.dataset.name}
                </a>{" "}
                <span className="muted">
                  {d.dataset.task}
                  {d.dataset.samples ? `, ${d.dataset.samples} samples` : ""}
                  {d.dataset.downloads
                    ? `, ${Number(d.dataset.downloads).toLocaleString()} downloads`
                    : ""}
                </span>
              </p>
              {d.dataset_source && (
                <p className="mode">via {d.dataset_source}</p>
              )}
            </section>
          )}
          <section>
            <h3>Variables</h3>
            <ul>
              <li><b>Independent:</b> {(d.variables.independent || []).join(", ")}</li>
              <li><b>Dependent:</b> {(d.variables.dependent || []).join(", ")}</li>
              <li><b>Control:</b> {(d.variables.control || []).join(", ")}</li>
            </ul>
          </section>
          {d.method && (
            <section>
              <h3>Method</h3>
              <p>{d.method}</p>
            </section>
          )}
          {Array.isArray(d.procedure) && d.procedure.length > 0 && (
            <section>
              <h3>Procedure</h3>
              <ol>{d.procedure.map((p: string, i: number) => <li key={i}>{p}</li>)}</ol>
            </section>
          )}
          {Array.isArray(d.success_criteria) && (
            <section>
              <h3>
                Success criteria{" "}
                {d.frozen && <span className="frozen">pre-registered</span>}
              </h3>
              <ul>
                {d.success_criteria.map((s: string, i: number) => <li key={i}>{s}</li>)}
              </ul>
            </section>
          )}
          {Array.isArray(d.analysis_plan) && d.analysis_plan.length > 0 && (
            <section>
              <h3>
                Analysis plan{" "}
                {d.frozen && <span className="frozen">frozen</span>}
              </h3>
              <ul>
                {d.analysis_plan.map((s: string, i: number) => <li key={i}>{s}</li>)}
              </ul>
            </section>
          )}
        </>
      )}

      {/* Analysis report shape */}
      {d.verdict && d.test && (
        <>
          <section>
            <h3>
              Verdict{" "}
              <span className={"verdict verdict--" + d.verdict}>
                {d.verdict.toUpperCase()}
              </span>
            </h3>
            <p className="muted">{d.decision_rule}</p>
          </section>

          {d.descriptive && (
            <section>
              <h3>Results (baseline vs. proposed)</h3>
              <MeansBar
                baseline={d.descriptive.baseline.mean}
                proposed={d.descriptive.proposed.mean}
              />
            </section>
          )}

          <section>
            <h3>{d.test.name}</h3>
            <table className="kv">
              <tbody>
                <tr><td>mean difference</td><td>{d.test.mean_diff}</td></tr>
                <tr><td>t ({"df=" + d.test.df})</td><td>{d.test.t}</td></tr>
                <tr><td>p-value</td><td>{d.test.p}{d.test.p < 0.05 ? " · significant" : ""}</td></tr>
                <tr><td>effect size (d)</td><td>{d.test.effect_size_d}</td></tr>
                <tr><td>95% CI</td><td>[{d.test.ci95?.join(", ")}]</td></tr>
              </tbody>
            </table>
          </section>

          <p className="mode">
            {d.data_source}
            {d.reproducibility === "pass" &&
              ` · reproducible (seed ${d.reproducible_seed})`}
          </p>
        </>
      )}

      {/* Manuscript shape */}
      {d.sections && (
        <div className="manuscript">
          <div className="paper-head">
            {d.title && <h2 className="paper-title">{d.title}</h2>}
            <button
              type="button"
              className="btn-download"
              onClick={() => downloadManuscript(d)}
            >
              <svg
                className="btn-download__icon"
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M12 3v12m0 0 4-4m-4 4-4-4" />
                <path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
              </svg>
              Download paper
            </button>
          </div>
          {d.consistency && (
            <p className="mode">
              {d.consistency.results_match_analysis
                ? "Results consistent with analysis"
                : "Results inconsistent with analysis"}
              {d.consistency.repaired ? " (auto-repaired)" : ""}
            </p>
          )}
          {["abstract", "introduction", "methods", "results", "discussion", "conclusion"].map(
            (sec) =>
              d.sections[sec] ? (
                <section key={sec}>
                  <h3>{sec}</h3>
                  <p>{d.sections[sec]}</p>
                </section>
              ) : null
          )}
          {Array.isArray(d.reference_links) && d.reference_links.length > 0 && (
            <section>
              <h3>References</h3>
              <ul className="sources">
                {d.reference_links.map((r: any) => (
                  <li key={r.id}>
                    {r.url ? (
                      <a href={r.url} target="_blank" rel="noopener noreferrer">
                        {r.formatted}
                      </a>
                    ) : (
                      r.formatted
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      )}

      {/* Peer review shape */}
      {d.recommendation && d.scores && (
        <>
          <section>
            <h3>
              Recommendation{" "}
              <span className={"rec rec--" + d.recommendation}>
                {d.recommendation.toUpperCase()}
                {d.loop_back_to ? ` → loop back to ${d.loop_back_to}` : ""}
              </span>
            </h3>
            {d.summary && <p className="reasoning">{d.summary}</p>}
          </section>

          <section>
            <h3>Scores</h3>
            {Object.entries(d.scores).map(([k, val]) => (
              <div key={k} className="bar__row">
                <span className="bar__label">{k}</span>
                <div className="bar__track">
                  <div
                    className="bar__fill bar__fill--prop"
                    style={{ width: `${Number(val) * 100}%` }}
                  />
                </div>
                <span className="bar__val">{Number(val).toFixed(2)}</span>
              </div>
            ))}
          </section>

          {d.claim_verification && (
            <p className="mode">
              claim verification: {d.claim_verification.passed}/
              {d.claim_verification.total} citations valid · reproducibility:{" "}
              {d.reproducibility}
            </p>
          )}

          {Array.isArray(d.weaknesses) && d.weaknesses.length > 0 && (
            <section>
              <h3>Weaknesses</h3>
              <ul>{d.weaknesses.map((w: string, i: number) => <li key={i}>{w}</li>)}</ul>
            </section>
          )}
          {Array.isArray(d.strengths) && d.strengths.length > 0 && (
            <section>
              <h3>Strengths</h3>
              <ul>{d.strengths.map((s: string, i: number) => <li key={i}>{s}</li>)}</ul>
            </section>
          )}
          {Array.isArray(d.ethical_concerns) && d.ethical_concerns.length > 0 && (
            <section>
              <h3>Ethics</h3>
              <ul>{d.ethical_concerns.map((e: string, i: number) => <li key={i}>{e}</li>)}</ul>
            </section>
          )}
        </>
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
