"""Tiny SQLite-backed store for Research Projects (M0).

Each project is persisted as a single JSON blob keyed by id. This is deliberately
the simplest thing that works; M1+ moves to Postgres + proper version rows.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import List, Optional

from .models import ResearchProject

DB_PATH = Path(__file__).resolve().parent.parent / "csra.db"


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id   TEXT PRIMARY KEY,
                data TEXT NOT NULL
            )
            """
        )


def save(project: ResearchProject) -> None:
    payload = project.model_dump_json()
    with _conn() as conn:
        conn.execute(
            "INSERT INTO projects (id, data) VALUES (?, ?) "
            "ON CONFLICT(id) DO UPDATE SET data = excluded.data",
            (project.id, payload),
        )


def get(project_id: str) -> Optional[ResearchProject]:
    with _conn() as conn:
        row = conn.execute(
            "SELECT data FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
    if row is None:
        return None
    return ResearchProject.model_validate_json(row["data"])


def list_all() -> List[ResearchProject]:
    with _conn() as conn:
        rows = conn.execute("SELECT data FROM projects").fetchall()
    return [ResearchProject.model_validate_json(r["data"]) for r in rows]
