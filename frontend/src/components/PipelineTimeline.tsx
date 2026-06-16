import type { ResearchProject } from "../types";
import { STAGES, STAGE_LABELS, REAL_STAGES } from "../types";

interface Props {
  project: ResearchProject;
}

export function PipelineTimeline({ project }: Props) {
  const currentIdx = STAGES.indexOf(project.stage as any);
  return (
    <div className="timeline">
      {STAGES.map((stage, i) => {
        const done =
          project.stage === "done" || i < currentIdx;
        const active = stage === project.stage;
        const real = REAL_STAGES.has(stage);
        return (
          <div
            key={stage}
            className={
              "stage" +
              (active ? " stage--active" : "") +
              (done ? " stage--done" : "")
            }
          >
            <div className="stage__dot">{done ? "✓" : i + 1}</div>
            <div className="stage__label">{STAGE_LABELS[stage]}</div>
            <div className={"stage__tag " + (real ? "tag--real" : "tag--stub")}>
              {real ? "LIVE" : "STUB"}
            </div>
            {active && (
              <div className="stage__status">{project.status}</div>
            )}
          </div>
        );
      })}
    </div>
  );
}
