"""Agent 2 — Hypothesis Generation (REAL, M2).

Reads the approved LiteratureReview from the blackboard and proposes ranked,
grounded, testable hypotheses. Uses the local LLM (Ollama) when available, with
an extractive fallback that derives hypotheses from the review's gaps. A real
`novelty_check` tool scores each candidate against the retrieved literature.

Returns (AgentOutput, AgentStep, status).
"""
from __future__ import annotations

import json
import re
from typing import Dict, List, Tuple

from .. import llm
from ..models import AgentOutput, AgentStep, MemoryEvent, ResearchProject, ToolCall

SYSTEM_PROMPT = (
    "You are the Hypothesis agent in a scientific research pipeline. From the "
    "literature review (gaps, open questions, and source papers with ids like S1), "
    "propose 2-3 ranked, TESTABLE, NOVEL hypotheses. RULES: (1) cite supporting "
    "source ids from the provided list; (2) never invent ids; (3) output ONLY JSON "
    'matching: {"candidates":[{"statement":str,"rationale":[{"text":str,'
    '"source_ids":[str]}],"testability":number,"supporting_ids":[str],'
    '"contradicting_ids":[str]}]}.'
)


def _word_set(text: str) -> set:
    return {w for w in re.findall(r"[a-z]{4,}", (text or "").lower())}


def _as_str_list(value) -> List[str]:
    """Coerce a possibly-string field into a list of strings.

    Guards against an upstream artifact storing gaps/open_questions as a single
    string, which would otherwise be iterated character-by-character in the prompt.
    """
    if value is None:
        return []
    if isinstance(value, str):
        s = value.strip()
        return [s] if s else []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [str(value).strip()]


def novelty_check(statement: str, source_words: Dict[str, set]) -> Dict:
    """Real (heuristic) novelty score: 1 - overlap with existing literature.

    Lower overlap with the retrieved papers => more novel. Also returns the
    nearest existing paper id. This is a deterministic computation, not a mock.
    """
    terms = _word_set(statement)
    if not terms:
        return {"novel": True, "score": 1.0, "nearest": None}
    nearest, best = None, -1.0
    for sid, words in source_words.items():
        if not words:
            continue
        overlap = len(terms & words) / len(terms)
        if overlap > best:
            best, nearest = overlap, sid
    score = round(max(0.0, 1.0 - best), 2)
    return {"novel": score > 0.5, "score": score, "nearest": nearest}


def _build_user_prompt(topic: str, gaps: List[str], open_qs: List[str],
                       sources: List[Dict]) -> str:
    lines = [f"Topic: {topic}", "", "Gaps:"]
    lines += [f"- {g}" for g in gaps] or ["- (none stated)"]
    lines += ["", "Open questions:"]
    lines += [f"- {q}" for q in open_qs] or ["- (none stated)"]
    lines += ["", "Source papers:"]
    for s in sources:
        lines.append(f"[{s['id']}] {s['title']} ({s.get('year','')})")
    lines += ["", "Produce the JSON hypothesis set now."]
    return "\n".join(lines)


def _fallback_candidates(gaps: List[str], sources: List[Dict]) -> List[Dict]:
    """Non-LLM hypotheses: turn each gap into a testable conjecture."""
    cands = []
    default_src = [sources[0]["id"]] if sources else []
    for g in (gaps or ["the identified gap"])[:3]:
        cands.append({
            "statement": (
                f"A method explicitly targeting '{g}' will measurably outperform "
                "current baselines on a standard benchmark."
            ),
            "rationale": [{"text": f"Motivated by the gap: {g}", "source_ids": default_src}],
            "testability": 0.8,
            "supporting_ids": default_src,
            "contradicting_ids": [],
        })
    return cands


def run_hypothesis(
    project: ResearchProject, version: int
) -> Tuple[AgentOutput, AgentStep, str]:
    topic = project.topic
    index = len(project.steps)
    review = project.latest_for_stage("lit_review")

    if review is None or not review.data.get("sources"):
        step = AgentStep(
            project_id=project.id, agent="hypothesis", index=index,
            system_prompt=SYSTEM_PROMPT,
            injected_context={"error": "no literature review available"},
            output_schema="HypothesisSet", plan="Read the literature review.",
            produced_version=version,
        )
        out = AgentOutput(
            agent="hypothesis", stage="hypothesis", version=version,
            confidence=0.0, mocked=False, produced_from_version=version,
            reasoning_summary="No literature review to build on. Run Agent 1 first.",
            data={"candidates": [], "needs_input": "Run the Literature Review first."},
        )
        return out, step, "needs_input"

    sources = review.data["sources"]
    gaps = _as_str_list(review.data.get("gaps"))
    open_qs = _as_str_list(review.data.get("open_questions"))
    synthesis = review.data.get("synthesis", [])
    valid_ids = {s["id"] for s in sources}

    # Per-source vocabulary (titles + any synthesis claims citing them) for novelty.
    source_words: Dict[str, set] = {s["id"]: _word_set(s["title"]) for s in sources}
    for c in synthesis:
        for sid in c.get("source_ids", []):
            if sid in source_words:
                source_words[sid] |= _word_set(c.get("text", ""))

    memory_events = [
        MemoryEvent(tier="working", op="read",
                    detail={"artifact": "LiteratureReview", "version": review.version,
                            "fields": ["gaps", "open_questions", "sources"]}),
    ]

    # ---- Generate candidates (LLM or fallback) ----
    user_prompt = _build_user_prompt(topic, gaps, open_qs, sources)
    used_llm = False
    in_tok = out_tok = 0
    tps = 0.0
    candidates: List[Dict] = []

    if llm.available():
        result = llm.generate(user_prompt, system=SYSTEM_PROMPT, json_mode=True)
        if result.ok:
            try:
                parsed = json.loads(result.text)
                candidates = parsed.get("candidates", [])
                used_llm = True
                in_tok, out_tok, tps = (
                    result.input_tokens, result.output_tokens, result.tokens_per_sec)
            except json.JSONDecodeError:
                candidates = _fallback_candidates(gaps, sources)
        else:
            candidates = _fallback_candidates(gaps, sources)
    else:
        candidates = _fallback_candidates(gaps, sources)

    if not candidates:
        candidates = _fallback_candidates(gaps, sources)

    # ---- Grounding enforcement + real novelty_check tool calls ----
    tool_calls: List[ToolCall] = []
    cleaned: List[Dict] = []
    for c in candidates:
        # Clean citations to valid retrieved ids only (no invented papers).
        c["supporting_ids"] = [i for i in c.get("supporting_ids", []) if i in valid_ids]
        c["contradicting_ids"] = [i for i in c.get("contradicting_ids", []) if i in valid_ids]
        for r in c.get("rationale", []):
            r["source_ids"] = [i for i in r.get("source_ids", []) if i in valid_ids]
        # Real novelty computation.
        nov = novelty_check(c.get("statement", ""), source_words)
        tool_calls.append(ToolCall(
            name="novelty_check",
            args={"statement": c.get("statement", "")[:80]},
            result=nov, latency_ms=1, ok=True,
        ))
        c["novelty"] = nov["score"]
        c.setdefault("testability", 0.8)
        cleaned.append(c)

    # Rank by testability * novelty (descending).
    cleaned.sort(key=lambda x: x.get("testability", 0) * x.get("novelty", 0), reverse=True)

    memory_events.append(MemoryEvent(
        tier="working", op="write",
        detail={"artifact": "HypothesisSet", "version": version},
    ))

    mode = f"Ollama ({llm.OLLAMA_MODEL})" if used_llm else "extractive fallback (no LLM)"
    step = AgentStep(
        project_id=project.id, agent="hypothesis", index=index,
        system_prompt=SYSTEM_PROMPT,
        injected_context={
            "from_artifact": "LiteratureReview",
            "read_version": review.version,
            "gaps": gaps,
            "open_questions": open_qs,
            "synthesis_mode": mode,
            "prompt_sent": user_prompt,
        },
        tool_schemas=[{
            "name": "novelty_check",
            "description": "Score a hypothesis's novelty against the retrieved literature.",
            "parameters": {"statement": "str"},
        }],
        output_schema="HypothesisSet",
        plan=(f"1) Read gaps + sources. 2) Draft candidates via {mode}. "
              "3) novelty_check each. 4) Clean citations. 5) Rank by testability×novelty."),
        tool_calls=tool_calls,
        memory_events=memory_events,
        input_tokens=in_tok, output_tokens=out_tok, tokens_per_sec=tps,
        produced_version=version,
    )
    out = AgentOutput(
        agent="hypothesis", stage="hypothesis", version=version,
        confidence=round(min(0.85, 0.5 + 0.1 * len(cleaned)), 2),
        mocked=False, produced_from_version=review.version,
        confidence_breakdown={
            "candidates": min(1.0, len(cleaned) / 3),
            "avg_testability": round(
                sum(c.get("testability", 0) for c in cleaned) / max(1, len(cleaned)), 2),
        },
        reasoning_summary=(
            f"Generated {len(cleaned)} grounded hypotheses via {mode}, ranked by "
            "testability×novelty. Awaiting human selection."
        ),
        data={"candidates": cleaned, "selected_index": None, "synthesis_mode": mode},
    )
    return out, step, "awaiting_approval"
