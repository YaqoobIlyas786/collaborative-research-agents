import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { ResearchProject } from "./types";
import { STAGE_LABELS } from "./types";
import { PipelineTimeline } from "./components/PipelineTimeline";
import { DataFlowDiagram } from "./components/DataFlowDiagram";
import { Inspector } from "./components/Inspector";
import { DocumentView } from "./components/DocumentView";

export function App() {
  const [topic, setTopic] = useState(
    "Self-supervised learning for time-series classification"
  );
  const [numPapers, setNumPapers] = useState(5);
  const [project, setProject] = useState<ResearchProject | null>(null);
  // Which stage's artifact the Document panel is showing. `null` = follow the
  // live stage; a stage id = the user is reviewing a past (or any completed) stage.
  const [viewStage, setViewStage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [theme, setTheme] = useState<"dark" | "light">(
    () => (localStorage.getItem("csra-theme") as "dark" | "light") || "dark"
  );
  const wsRef = useRef<WebSocket | null>(null);

  // Apply + persist the theme on the <html> element.
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("csra-theme", theme);
  }, [theme]);

  // Subscribe to live updates over WebSocket whenever we have a project.
  useEffect(() => {
    if (!project) return;
    const ws = new WebSocket(
      `ws://127.0.0.1:8000/projects/${project.id}/stream`
    );
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.type === "project") setProject(msg.project);
    };
    wsRef.current = ws;
    return () => ws.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project?.id]);

  async function run<T>(fn: () => Promise<T>) {
    setBusy(true);
    setError(null);
    try {
      return await fn();
    } catch (e: any) {
      setError(e.message || String(e));
    } finally {
      setBusy(false);
    }
  }

  const create = () =>
    run(async () => {
      setViewStage(null);
      setProject(await api.createProject(topic, numPapers));
    });
  const advance = () =>
    run(async () => setProject(await api.advance(project!.id)));
  const approve = () =>
    run(async () => setProject(await api.checkpoint(project!.id, "approve")));
  const reject = () =>
    run(async () => setProject(await api.checkpoint(project!.id, "reject")));
  const select = (i: number) =>
    run(async () =>
      setProject(await api.checkpoint(project!.id, "select", i))
    );

  // The LIVE stage's artifact — what the checkpoint controls act on.
  const currentOutput =
    project && project.stage !== "done"
      ? [...project.versions].reverse().find((v) => v.stage === project.stage) ??
        null
      : project
      ? project.versions[project.versions.length - 1] ?? null
      : null;

  // The stage the Document panel is rendering. When the user has clicked a past
  // stage we show that one; otherwise we follow the live stage.
  const liveStage = currentOutput?.stage ?? null;
  const viewedOutput =
    project && viewStage
      ? [...project.versions].reverse().find((v) => v.stage === viewStage) ??
        currentOutput
      : currentOutput;
  const reviewingPast = !!viewStage && viewStage !== liveStage;

  // Stages that already have an artifact to inspect (clickable in the timeline).
  const stagesWithOutput = new Set(
    (project?.versions || []).map((v) => v.stage)
  );

  function selectStage(stage: string) {
    // Clicking the live stage returns to "follow live".
    setViewStage(stage === liveStage ? null : stage);
  }

  const isHypothesisCheckpoint =
    project?.stage === "hypothesis" && project?.status === "awaiting_approval";

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="brand__mark" aria-hidden="true">Cs</div>
          <div>
            <h1>CSRA</h1>
            <span className="subtitle">
              <span className="live-dot" aria-hidden="true" />
              Collaborative Scientific Research Agents
            </span>
          </div>
        </div>
        <div className="topbar__right">
          {project && (
            <div className="projmeta">
              <span className="pill">{project.stage}</span>
              <span className="pill pill--status">{project.status}</span>
            </div>
          )}
          <button
            className="themetoggle ghost"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            title="Toggle light / dark theme"
          >
            {theme === "dark" ? "Light" : "Dark"}
          </button>
        </div>
      </header>

      {!project ? (
        <div className="create">
          <h2>Start a research project</h2>
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Research topic…"
          />
          <label className="papers">
            How many papers should the agent find &amp; cite?
            <input
              type="number"
              min={1}
              max={25}
              value={numPapers}
              onChange={(e) =>
                setNumPapers(
                  Math.max(1, Math.min(25, Number(e.target.value) || 1))
                )
              }
            />
          </label>
          <button onClick={create} disabled={busy || !topic.trim()}>
            Create project
          </button>
          {error && <p className="error">{error}</p>}
        </div>
      ) : (
        <>
          <PipelineTimeline
            project={project}
            viewStage={viewStage}
            stagesWithOutput={stagesWithOutput}
            onSelectStage={selectStage}
          />

          <DataFlowDiagram project={project} />

          <div className="controls">
            {(project.status === "pending" ||
              project.status === "failed" ||
              project.status === "needs_input") &&
              project.stage !== "done" && (
                <button onClick={advance} disabled={busy}>
                  {project.status === "pending" ? "Run stage" : "Retry stage"} (
                  {STAGE_LABELS[project.stage] || project.stage})
                </button>
              )}
            {(project.status === "failed" || project.status === "needs_input") && (
              <span className="warn-text">
                {project.status === "failed" ? "Stage failed" : "Needs your input"}.
                See the Document panel.
              </span>
            )}
            {project.status === "running" && (
              <span className="running">agent running…</span>
            )}
            {project.status === "awaiting_approval" && !isHypothesisCheckpoint && (
              <>
                <span className="muted">Checkpoint:</span>
                <button onClick={approve} disabled={busy}>Approve</button>
                <button onClick={reject} disabled={busy} className="ghost">
                  Reject &amp; re-run
                </button>
              </>
            )}
            {isHypothesisCheckpoint && (
              <>
                <span className="muted">Select a hypothesis to pursue:</span>
                {(currentOutput?.data?.candidates || []).map(
                  (_h: any, i: number) => (
                    <button key={i} onClick={() => select(i)} disabled={busy}>
                      Select #{i + 1}
                    </button>
                  )
                )}
              </>
            )}
            {project.stage === "done" && (
              <span className="done">Pipeline complete</span>
            )}
            {error && <span className="error">{error}</span>}
          </div>

          <div className="grid">
            <div className="docwrap">
              {reviewingPast && (
                <div className="reviewbar">
                  <span>
                    Reviewing past stage:{" "}
                    <b>{STAGE_LABELS[viewStage!] || viewStage}</b>. The pipeline
                    is still live at <b>{STAGE_LABELS[liveStage!] || liveStage}</b>.
                  </span>
                  <button className="ghost" onClick={() => setViewStage(null)}>
                    Return to live
                  </button>
                </div>
              )}
              <DocumentView output={viewedOutput} />
            </div>
            <Inspector steps={project.steps} />
          </div>
        </>
      )}

      <footer className="foot">
        <span className="muted">
          Six agents (literature review, hypothesis, experiment design, analysis,
          writing, and peer review) collaborate through a shared blackboard, with
          a human checkpoint at every stage.
        </span>
      </footer>
    </div>
  );
}
