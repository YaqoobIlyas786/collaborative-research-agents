"""Dataset recommendation for Agent 3.

Primary path: a LIVE search of the public Hugging Face Datasets API (free, no key)
— so the recommended dataset is real, current, and chosen from the whole hub,
just like Agent 1's arXiv search. Fallback path: a small curated catalog used
only if the network is unavailable, so the demo never breaks offline.

Stdlib-only (urllib).
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from typing import Dict, List, Optional, Tuple

HF_ENDPOINT = "https://huggingface.co/api/datasets"


class DatasetSearchError(Exception):
    """Raised when every live search attempt fails (network/parse)."""


# ---- Offline fallback catalog (used only if Hugging Face is unreachable) ----

CATALOG: List[Dict] = [
    {"name": "Cora", "task": "node classification (citation graph)",
     "tags": ["graph", "gnn", "node", "citation", "network", "contrastive"],
     "url": "https://relational.fit.cvut.cz/dataset/CORA", "samples": 2708, "features": 1433},
    {"name": "ogbn-arxiv", "task": "node classification (large citation graph)",
     "tags": ["graph", "gnn", "arxiv", "node", "ogb", "scalable"],
     "url": "https://ogb.stanford.edu/docs/nodeprop/", "samples": 169343, "features": 128},
    {"name": "UCR Time Series Archive", "task": "time-series classification",
     "tags": ["time", "series", "temporal", "sequence", "signal", "forecasting"],
     "url": "https://www.cs.ucr.edu/~eamonn/time_series_data_2018/", "samples": None, "features": None},
    {"name": "CIFAR-10", "task": "image classification",
     "tags": ["image", "vision", "cnn", "visual", "augmentation", "self-supervised"],
     "url": "https://www.cs.toronto.edu/~kriz/cifar.html", "samples": 60000, "features": 3072},
    {"name": "MNIST", "task": "handwritten digit classification",
     "tags": ["image", "digit", "vision", "mnist", "baseline"],
     "url": "https://yann.lecun.com/exdb/mnist/", "samples": 70000, "features": 784},
    {"name": "IMDB Reviews", "task": "binary sentiment classification",
     "tags": ["text", "nlp", "sentiment", "language", "review", "transformer"],
     "url": "https://ai.stanford.edu/~amaas/data/sentiment/", "samples": 50000, "features": None},
    {"name": "UCI Adult (Census Income)", "task": "tabular binary classification",
     "tags": ["tabular", "census", "income", "structured", "fairness"],
     "url": "https://archive.ics.uci.edu/dataset/2/adult", "samples": 48842, "features": 14},
    {"name": "UCI Iris", "task": "multiclass classification",
     "tags": ["tabular", "classic", "iris", "flower", "small"],
     "url": "https://archive.ics.uci.edu/dataset/53/iris", "samples": 150, "features": 4},
]
_DEFAULT = CATALOG[6]

_STOP = {"for", "the", "and", "with", "using", "based", "via", "of", "to",
         "in", "on", "a", "an", "learning", "method", "methods", "approach"}


def _words(text: str) -> List[str]:
    return re.findall(r"[a-z]{3,}", (text or "").lower())


def _candidates(query: str) -> List[str]:
    """Search phrases to try, most-specific first.

    HF search matches dataset *names*, so we try progressively shorter *tail*
    phrases of the (stopword-cleaned) topic — e.g. for "contrastive learning for
    graph neural networks": "contrastive graph neural networks" → "graph neural
    networks" → "neural networks" → "networks". This lands on the core noun
    phrase instead of an unrelated word that merely appears in a dataset name.
    """
    words = [w for w in _words(query) if w not in _STOP]
    cands: List[str] = []
    for start in range(len(words)):
        phrase = " ".join(words[start:])
        if phrase and phrase not in cands:
            cands.append(phrase)
    return cands


# ---- Live Hugging Face search ----

def _hf_query(q: str, limit: int, timeout: float = 10.0) -> List[Dict]:
    params = {
        "search": q, "limit": limit, "sort": "downloads",
        "direction": -1, "full": "true",
    }
    url = f"{HF_ENDPOINT}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "CSRA/0.1 (seminar project)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read())

    results: List[Dict] = []
    for item in data:
        ds_id = item.get("id", "")
        if not ds_id:
            continue
        task = None
        for t in item.get("tags", []) or []:
            if isinstance(t, str) and t.startswith("task_categories:"):
                task = t.split(":", 1)[1].replace("-", " ")
                break
        results.append({
            "name": ds_id,
            "task": task or "dataset",
            "url": f"https://huggingface.co/datasets/{ds_id}",
            "samples": None,
            "features": None,
            "downloads": item.get("downloads", 0),
            "likes": item.get("likes", 0),
        })
    return results


def search_huggingface(query: str, limit: int = 5) -> Tuple[List[Dict], Optional[str]]:
    """Try the full query, then distinctive single terms, until something hits.

    Returns (results, query_used). Raises DatasetSearchError only if *every*
    attempt errored on the network (so empty-but-online falls back gracefully).
    """
    candidates = [query] + _candidates(query)
    any_success = False
    last_err: Optional[Exception] = None
    tried = set()
    for q in candidates:
        q = (q or "").strip()
        if not q or q in tried:
            continue
        tried.add(q)
        try:
            res = _hf_query(q, limit)
            any_success = True
        except Exception as exc:  # network / parse
            last_err = exc
            continue
        if res:
            return res, q
    if not any_success and last_err is not None:
        raise DatasetSearchError(f"Hugging Face search failed: {last_err}")
    return [], None


# ---- Offline catalog match ----

def _catalog_match(query: str) -> Dict:
    qw = set(_words(query))
    scored = sorted(
        ((len(qw & set(d["tags"])), d) for d in CATALOG),
        key=lambda x: x[0], reverse=True,
    )
    best_score, best = scored[0]
    if best_score == 0:
        best = _DEFAULT
    alt = scored[1][1]["name"] if len(scored) > 1 else None
    return {"dataset": best, "match_score": best_score, "matched": best_score > 0,
            "alternative": alt}


# ---- Public tool ----

def recommend_dataset(query: str) -> Dict:
    """Recommend a dataset — live Hugging Face search first, catalog as fallback."""
    try:
        results, used_q = search_huggingface(query, limit=5)
    except DatasetSearchError:
        results = []
        used_q = None

    if results:
        best = results[0]
        return {
            "dataset": best,
            "source": "huggingface",
            "match_score": best.get("downloads", 0),
            "matched": True,
            "alternative": results[1]["name"] if len(results) > 1 else None,
            "query_used": used_q,
        }

    # Offline fallback.
    rec = _catalog_match(query)
    rec["source"] = "catalog (offline fallback)"
    rec["query_used"] = None
    return rec
