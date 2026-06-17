import type { ResearchProject } from "../types";
import { STAGES } from "../types";

interface Props {
  project: ResearchProject;
}

// Short node labels + the artifact that flows OUT of each stage to the next.
const NODES = [
  { short: "Literature\nReview", out: "review" },
  { short: "Hypothesis", out: "hypothesis" },
  { short: "Experiment", out: "plan" },
  { short: "Data\nAnalysis", out: "results" },
  { short: "Paper\nWriting", out: "manuscript" },
  { short: "Peer\nReview", out: "" },
];

/**
 * Animated left-to-right pipeline showing data flowing between agents through
 * the shared blackboard. Completed handoffs flow green; the current handoff
 * animates a moving "data packet" labelled with the artifact being transferred.
 */
export function DataFlowDiagram({ project }: Props) {
  const done = project.stage === "done";
  const currentIdx = done ? STAGES.length : STAGES.indexOf(project.stage as any);
  const running = project.status === "running";

  // Layout maths — wide spacing so edge labels fit cleanly between nodes.
  const W = 1280;
  const H = 150;
  const cellW = W / 6;
  const cy = 70;
  const rw = 116;
  const rh = 64;
  const cx = (i: number) => i * cellW + cellW / 2;

  function nodeState(i: number): "done" | "active" | "future" {
    if (done || i < currentIdx) return "done";
    if (i === currentIdx) return "active";
    return "future";
  }

  // Dataset names come from a live lookup and can be long `owner/Some_Long_Name`
  // strings. SVG <text> doesn't wrap, so keep only the basename and cap length
  // with an ellipsis so the edge label never overflows into the nodes. The gap
  // between two nodes is only ~97 units wide, so keep this short.
  function shortName(name: string, max = 16): string {
    const base = name.split("/").pop() || name;
    return base.length > max ? base.slice(0, max - 1).trimEnd() + "…" : base;
  }

  // A short, meaningful summary of WHAT each handoff carries. For the real
  // agents (0,1) the numbers come from the actual artifact; the stubbed ones
  // show what that artifact would contain.
  function detailFor(i: number): string {
    const src = [...project.versions].reverse().find((v) => v.stage === STAGES[i]);
    const d: any = src?.data || {};
    if (i === 0) return src ? `${(d.sources || []).length} papers · ${(d.gaps || []).length} gaps` : "";
    if (i === 1) return src ? `${(d.candidates || []).length} ideas` : "";
    if (i === 2) return src && d.dataset ? shortName(d.dataset.name) : "variables · method";
    if (i === 3) return src && d.verdict ? `${d.verdict}` : "stats · verdict";
    return src && d.references ? `${d.references.length} refs` : "sections · refs";
  }

  // Geometry for the 5 edges (between consecutive nodes).
  const edges = NODES.slice(0, 5).map((n, i) => {
    const x1 = cx(i) + rw / 2;
    const x2 = cx(i + 1) - rw / 2;
    const flowed = done || i < currentIdx;
    const isCurrent = i === currentIdx - 1;
    return {
      i,
      x1,
      x2,
      mid: (x1 + x2) / 2,
      out: n.out,
      detail: detailFor(i),
      flowed,
      isCurrent,
    };
  });

  return (
    <div className="flowdiagram">
      <div className="flow__head">
        <h2>Live data flow</h2>
        <span className="muted">
          agents hand off data through the shared blackboard
        </span>
      </div>
      <div className="flow__scroll">
        <svg viewBox={`0 0 ${W} ${H}`} className="flow__svg">
          <defs>
            <marker
              id="arrow"
              markerWidth="8"
              markerHeight="8"
              refX="6"
              refY="3"
              orient="auto"
            >
              <path d="M0,0 L6,3 L0,6 Z" className="flow__arrowhead" />
            </marker>
          </defs>

          {/* 1. Edges + moving packets (under everything) */}
          {edges.map((e) => {
            const cls =
              "flow__edge " +
              (e.flowed ? "flow__edge--flow" : "flow__edge--future") +
              (e.isCurrent ? " flow__edge--current" : "");
            return (
              <g key={"e" + e.i}>
                <line
                  x1={e.x1}
                  y1={cy}
                  x2={e.x2}
                  y2={cy}
                  className={cls}
                  markerEnd="url(#arrow)"
                />
                {e.flowed && (
                  <circle r={5} className="flow__packet">
                    <animateMotion
                      dur={e.isCurrent ? "1.3s" : "2.2s"}
                      repeatCount="indefinite"
                      path={`M${e.x1},${cy} L${e.x2},${cy}`}
                    />
                  </circle>
                )}
              </g>
            );
          })}

          {/* 2. Nodes */}
          {NODES.map((n, i) => {
            const st = nodeState(i);
            const pulse = st === "active" && (running || project.status !== "done");
            return (
              <g key={"n" + i}>
                <rect
                  x={cx(i) - rw / 2}
                  y={cy - rh / 2}
                  width={rw}
                  height={rh}
                  rx={10}
                  className={
                    "flow__node flow__node--" + st + (pulse ? " flow__node--pulse" : "")
                  }
                />
                <text
                  x={cx(i)}
                  y={cy - 6}
                  className="flow__nodenum"
                  textAnchor="middle"
                >
                  {st === "done" ? "✓" : i + 1}
                </text>
                {n.short.split("\n").map((line, li) => (
                  <text
                    key={li}
                    x={cx(i)}
                    y={cy + 12 + li * 13}
                    className="flow__nodelabel"
                    textAnchor="middle"
                  >
                    {line}
                  </text>
                ))}
              </g>
            );
          })}

          {/* 3. Edge labels LAST (on top of nodes) so they're never clipped.
                 Line 1 = what artifact; line 2 = a meaningful summary of it. */}
          {edges.map((e) =>
            e.flowed && e.out ? (
              <g key={"l" + e.i}>
                <text
                  x={e.mid}
                  y={cy - 40}
                  className="flow__edgelabel"
                  textAnchor="middle"
                >
                  {e.out}
                </text>
                {e.detail && (
                  <text
                    x={e.mid}
                    y={cy - 24}
                    className="flow__edgedetail"
                    textAnchor="middle"
                  >
                    {e.detail}
                  </text>
                )}
              </g>
            ) : null
          )}
        </svg>
      </div>
    </div>
  );
}
