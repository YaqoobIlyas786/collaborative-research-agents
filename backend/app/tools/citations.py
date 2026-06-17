"""Citation formatting tool for Agent 5.

Turns the retrieved arXiv sources into a formatted reference list. Deterministic,
so the manuscript's references are always grounded in real papers (never invented).
"""
from __future__ import annotations

from typing import Dict, List


def format_citations(sources: List[Dict]) -> List[Dict]:
    refs: List[Dict] = []
    for s in sources:
        authors = s.get("authors") or []
        if authors:
            astr = authors[0] + (" et al." if len(authors) > 1 else "")
        else:
            astr = "Unknown"
        ref = f"[{s['id']}] {astr} ({s.get('year', 'n.d.')}). {s.get('title', '')}."
        if s.get("arxiv_id"):
            ref += f" arXiv:{s['arxiv_id']}."
        refs.append({"id": s["id"], "formatted": ref, "url": s.get("url", "")})
    return refs
