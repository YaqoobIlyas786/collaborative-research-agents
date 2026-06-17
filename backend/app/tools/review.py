"""Verification tool for Agent 6 (Peer Review).

Real, deterministic checks the peer reviewer runs before judging the paper:
citation verification, reproducibility, and an ethics checklist. No LLM here —
this is the factual basis the critique must respect.
"""
from __future__ import annotations

import re
from typing import Dict, List

# Dataset signals that warrant an ethics note.
_SENSITIVE = {
    "census": "fairness/bias (socio-economic attributes)",
    "income": "fairness/bias (socio-economic attributes)",
    "adult": "fairness/bias (socio-economic attributes)",
    "face": "privacy / biometric data",
    "medical": "privacy / health data",
    "health": "privacy / health data",
    "clinical": "privacy / health data",
    "patient": "privacy / health data",
}


def verify_manuscript(
    sections: Dict[str, str],
    sources: List[Dict],
    analysis_data: Dict,
    consistency: Dict,
    dataset: Dict,
) -> Dict:
    text = " ".join(v for v in sections.values() if v)

    # --- Citation verification ---
    cited_ids = set(re.findall(r"S\d+", text))
    valid_ids = {s["id"] for s in sources}
    valid = cited_ids & valid_ids
    total = len(cited_ids)
    citation_rate = (len(valid) / total) if total else 0.0

    # --- Reproducibility ---
    reproducible = analysis_data.get("reproducibility") == "pass"

    # --- Results consistency (from Agent 5's guard) ---
    results_consistent = bool(consistency.get("results_match_analysis"))

    # --- Ethics checklist ---
    ethics: List[str] = []
    blob = f"{dataset.get('name', '')} {dataset.get('task', '')}".lower()
    for kw, note in _SENSITIVE.items():
        if kw in blob:
            ethics.append(f"Dataset may raise {note} — discuss mitigations.")
            break
    if not ethics:
        ethics.append("Public benchmark; no human-subjects or personal data identified.")
    ethics.append("Reported metrics are simulated — must be stated explicitly.")

    return {
        "citations_cited": total,
        "citations_valid": len(valid),
        "citation_rate": round(citation_rate, 2),
        "reproducible": reproducible,
        "results_consistent": results_consistent,
        "ethics_notes": ethics,
    }
