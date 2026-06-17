"""FastAPI app for the CSRA M0 spine.

Endpoints (ARCHITECTURE.md §9):
  POST /projects                 create a project
  GET  /projects                 list projects
  GET  /projects/{id}            full project (blackboard snapshot)
  POST /projects/{id}/advance    run the current stage's (mocked) agent
  POST /projects/{id}/checkpoint human decision: approve | reject | select
  GET  /projects/{id}/steps      glass-box trace log
  WS   /projects/{id}/stream     live updates (broadcast on every change)
"""
from __future__ import annotations

import asyncio
from typing import Dict, List

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from . import orchestrator, store
from .models import (
    CheckpointRequest,
    CreateProjectRequest,
    ResearchProject,
)

app = FastAPI(title="CSRA — M0 Spine", version="0.1.0")

# Allow the Vite dev server AND a Vercel/Render-hosted frontend to talk to this
# locally-running backend. The browser sends the page's origin (e.g.
# https://csra.vercel.app); we accept any *.vercel.app / *.onrender.com origin via
# a regex so you don't have to hard-code the exact deployment URL.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost",
    ],
    allow_origin_regex=r"https://.*\.(vercel\.app|onrender\.com)",
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    store.init_db()


# ---- WebSocket connection manager (one room per project) ----


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: Dict[str, List[WebSocket]] = {}

    async def connect(self, project_id: str, ws: WebSocket) -> None:
        await ws.accept()
        self._rooms.setdefault(project_id, []).append(ws)

    def disconnect(self, project_id: str, ws: WebSocket) -> None:
        room = self._rooms.get(project_id, [])
        if ws in room:
            room.remove(ws)

    async def broadcast(self, project_id: str, message: dict) -> None:
        for ws in list(self._rooms.get(project_id, [])):
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect(project_id, ws)


manager = ConnectionManager()


async def _broadcast_project(project: ResearchProject) -> None:
    await manager.broadcast(
        project.id,
        {"type": "project", "project": project.model_dump(mode="json")},
    )


# ---- REST endpoints ----


@app.post("/projects")
async def create_project(req: CreateProjectRequest):
    n = max(1, min(req.num_papers or 5, 25))   # clamp 1..25
    project = ResearchProject(topic=req.topic, num_papers=n)
    store.save(project)
    return project.model_dump(mode="json")


@app.get("/projects")
async def list_projects():
    return [p.model_dump(mode="json") for p in store.list_all()]


def _require(project_id: str) -> ResearchProject:
    project = store.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")
    return project


@app.get("/projects/{project_id}")
async def get_project(project_id: str):
    return _require(project_id).model_dump(mode="json")


@app.post("/projects/{project_id}/advance")
async def advance_project(project_id: str):
    project = _require(project_id)
    try:
        # The mocked agent does a small blocking sleep; run it off the event loop.
        project = await asyncio.to_thread(orchestrator.advance, project)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    store.save(project)
    await _broadcast_project(project)
    return project.model_dump(mode="json")


@app.post("/projects/{project_id}/checkpoint")
async def checkpoint_project(project_id: str, req: CheckpointRequest):
    project = _require(project_id)
    try:
        project = orchestrator.apply_checkpoint(
            project, req.action, req.note, req.selected_index
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    store.save(project)
    await _broadcast_project(project)
    return project.model_dump(mode="json")


@app.get("/projects/{project_id}/steps")
async def get_steps(project_id: str):
    project = _require(project_id)
    return [s.model_dump(mode="json") for s in project.steps]


@app.websocket("/projects/{project_id}/stream")
async def stream(ws: WebSocket, project_id: str):
    await manager.connect(project_id, ws)
    # Send current state immediately on connect.
    project = store.get(project_id)
    if project is not None:
        await ws.send_json({"type": "project", "project": project.model_dump(mode="json")})
    try:
        while True:
            # We don't expect inbound messages; keep the socket alive.
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(project_id, ws)


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/llm/health")
async def llm_health():
    """Report whether the configured Ollama server is reachable (and which model)."""
    from . import llm
    reachable = await asyncio.to_thread(llm.available)
    return {
        "available": reachable,
        "url": llm.OLLAMA_URL,
        "model": llm.OLLAMA_MODEL,
        "mode": f"Ollama ({llm.OLLAMA_MODEL})" if reachable else "fallback (no LLM)",
    }
