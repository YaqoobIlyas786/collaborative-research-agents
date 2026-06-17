import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { ResearchProject } from "./types";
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
    run(async () => setProject(await api.createProject(topic, numPapers)));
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

  const currentOutput =
    project && project.stage !== "done"
      ? [...project.versions].reverse().find((v) => v.stage === project.stage) ??
        null
      : project
      ? project.versions[project.versions.length - 1] ?? null
      : null;

  const isHypothesisCheckpoint =
    project?.stage === "hypothesis" && project?.status === "awaiting_approval";

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1>CSRA</h1>
          <span className="subtitle">
            Collaborative Scientific Research Agent · all 6 agents live 🟢
          </span>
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
            {theme === "dark" ? "☀ Light" : "☾ Dark"}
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
          <PipelineTimeline project={project} />

          <DataFlowDiagram project={project} />

          <div className="controls">
            {(project.status === "pending" ||
              project.status === "failed" ||
              project.status === "needs_input") &&
              project.stage !== "done" && (
                <button onClick={advance} disabled={busy}>
                  {project.status === "pending" ? "▶ Run stage" : "↻ Retry stage"} (
                  {project.stage})
                </button>
              )}
            {(project.status === "failed" || project.status === "needs_input") && (
              <span className="warn-text">
                {project.status === "failed" ? "stage failed" : "needs your input"} —
                see Document panel
              </span>
            )}
            {project.status === "running" && (
              <span className="running">agent running…</span>
            )}
            {project.status === "awaiting_approval" && !isHypothesisCheckpoint && (
              <>
                <span className="muted">Checkpoint:</span>
                <button onClick={approve} disabled={busy}>✓ Approve</button>
                <button onClick={reject} disabled={busy} className="ghost">
                  ✗ Reject (re-run)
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
              <span className="done">Pipeline complete ✓</span>
            )}
            {error && <span className="error">{error}</span>}
          </div>

          <div className="grid">
            <DocumentView output={currentOutput} />
            <Inspector steps={project.steps} />
          </div>
        </>
      )}

      <footer className="foot">
        <span className="muted">
          All six agents are live — real arXiv search, local LLM, dataset search,
          real statistics, manuscript writing, and verified peer review. Every
          trace in the Inspector is real.
        </span>
      </footer>
    </div>
  );
}
