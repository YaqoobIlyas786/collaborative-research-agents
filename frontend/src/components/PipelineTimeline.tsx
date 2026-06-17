import type { ResearchProject } from "../types";
import { STAGES, STAGE_LABELS, REAL_STAGES } from "../types";

interface Props {
  project: ResearchProject;
  /** Stage currently being reviewed in the Document panel (null = follow live). */
  viewStage?: string | null;
  /** Stages that already have an artifact and so can be opened. */
  stagesWithOutput?: Set<string>;
  /** Click handler to open a stage's artifact. */
  onSelectStage?: (stage: string) => void;
}

export function PipelineTimeline({
  project,
  viewStage,
  stagesWithOutput,
  onSelectStage,
}: Props) {
  const currentIdx = STAGES.indexOf(project.stage as any);
  return (
    <div className="timeline">
      {STAGES.map((stage, i) => {
        const done =
          project.stage === "done" || i < currentIdx;
        const active = stage === project.stage;
        const real = REAL_STAGES.has(stage);
        // A stage is openable once it has produced an artifact.
        const openable = !!stagesWithOutput?.has(stage) && !!onSelectStage;
        const viewing = viewStage === stage;
        return (
          <div
            key={stage}
            role={openable ? "button" : undefined}
            tabIndex={openable ? 0 : undefined}
            title={openable ? "Click to view this stage's output" : undefined}
            onClick={openable ? () => onSelectStage!(stage) : undefined}
            onKeyDown={
              openable
                ? (e) => {
                    if (e.key === "Enter" || e.key === " ") onSelectStage!(stage);
                  }
                : undefined
            }
            className={
              "stage" +
              (active ? " stage--active" : "") +
              (done ? " stage--done" : "") +
              (openable ? " stage--clickable" : "") +
              (viewing ? " stage--viewing" : "")
            }
          >
            <div className="stage__head">
              <span className="stage__dot">{done ? "✓" : i + 1}</span>
              <span className="stage__label">{STAGE_LABELS[stage]}</span>
            </div>
            <div className="stage__foot">
              <span className={"stage__tag " + (real ? "tag--real" : "tag--stub")}>
                {real ? "LIVE" : "STUB"}
              </span>
              {active && <span className="stage__status">{project.status}</span>}
              {viewing && !active && (
                <span className="stage__status">viewing</span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
