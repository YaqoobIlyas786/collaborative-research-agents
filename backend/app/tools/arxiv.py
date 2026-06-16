"""Real paper search via the public arXiv API (free, no API key).

Returns real papers with real abstract-page URLs, so every citation the agent
makes is verifiable. Uses only the Python standard library (urllib + ElementTree).
"""
from __future__ import annotations

import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Dict, List

ARXIV_ENDPOINT = "http://export.arxiv.org/api/query"
_NS = {"atom": "http://www.w3.org/2005/Atom"}


class ArxivError(Exception):
    """Raised when the arXiv search cannot complete (network / parse error)."""


def _clean(text: str) -> str:
    return " ".join(text.split()) if text else ""


def search_arxiv(query: str, limit: int = 5, timeout: float = 12.0) -> List[Dict]:
    """Search arXiv and return a list of real papers.

    Each paper: {arxiv_id, title, authors, year, url, abstract}.
    Raises ArxivError on network/parse failure (so the agent can fail honestly).
    """
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": limit,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    url = f"{ARXIV_ENDPOINT}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "CSRA/0.1 (seminar project)"})

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except Exception as exc:  # network, timeout, HTTP error
        raise ArxivError(f"arXiv request failed: {exc}") from exc

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ArxivError(f"could not parse arXiv response: {exc}") from exc

    papers: List[Dict] = []
    for entry in root.findall("atom:entry", _NS):
        id_url = _clean(entry.findtext("atom:id", default="", namespaces=_NS))
        # id_url looks like http://arxiv.org/abs/2401.12345v1
        arxiv_id = id_url.rsplit("/abs/", 1)[-1] if "/abs/" in id_url else id_url
        title = _clean(entry.findtext("atom:title", default="", namespaces=_NS))
        abstract = _clean(entry.findtext("atom:summary", default="", namespaces=_NS))
        published = entry.findtext("atom:published", default="", namespaces=_NS)
        year = published[:4] if published else ""
        authors = [
            _clean(a.findtext("atom:name", default="", namespaces=_NS))
            for a in entry.findall("atom:author", _NS)
        ]
        papers.append({
            "arxiv_id": arxiv_id,
            "title": title,
            "authors": authors,
            "year": year,
            "url": id_url.replace("http://", "https://"),
            "abstract": abstract,
        })
    return papers
