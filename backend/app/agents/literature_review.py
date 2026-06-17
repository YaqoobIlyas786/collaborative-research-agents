"""Agent 1 — Literature Review (REAL, M1).

Pipeline for one run:
  1. Search arXiv for the topic (real papers + real links).
  2. Ask the local LLM (Ollama) to synthesize a grounded review as JSON.
     If Ollama is offline or returns bad JSON, fall back to an extractive
     synthesis built directly from the abstracts (still grounded, still real).
  3. Enforce grounding: drop any claim that cites a paper we did not retrieve.
  4. Emit a fully-populated AgentStep (real prompt, real tool call, tokens).

Returns (AgentOutput, AgentStep, status) where status is one of
"awaiting_approval" | "needs_input" | "failed".
"""
from __future__ import annotations

import json
import re
import time
from typing import Dict, List, Tuple

from .. import llm
from ..models import AgentOutput, AgentStep, MemoryEvent, ResearchProject, ToolCall
from ..tools import ArxivError, search_arxiv

SYSTEM_PROMPT = (
    "You are the Literature Review agent in a scientific research pipeline. "
    "Given a topic and a list of REAL papers (each with an id like S1), produce a "
    "grounded literature review. RULES: (1) every synthesis claim MUST cite at "
    "least one paper id from the provided list; (2) never invent papers or ids; "
    "(3) output ONLY JSON matching this schema: "
    '{"synthesis":[{"text":str,"source_ids":[str]}],'
    '"gaps":[str],"open_questions":[str],"key_methods":[str]}.'
)


def _word_set(text: str) -> set:
    return {w for w in re.findall(r"[a-z]{4,}", (text or "").lower())}


def _as_str_list(value) -> List[str]:
    """Coerce an LLM field into a list of strings.

    The schema asks for list-typed fields (gaps/open_questions/key_methods) but a
    local model can return a single string. Iterating that string elsewhere would
    split it character-by-character, so normalize the type at the source.
    """
    if value is None:
        return []
    if isinstance(value, str):
        s = value.strip()
        return [s] if s else []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [str(value).strip()]


def _build_user_prompt(topic: str, sources: List[Dict]) -> str:
    lines = [f"Topic: {topic}", "", "Papers:"]
    for s in sources:
        # Truncate abstracts to manage the (small) local context window (§6.3).
        abstract = (s["abstract"] or "")[:500]
        authors = ", ".join(s["authors"][:3]) or "unknown"
        lines.append(f"[{s['id']}] {s['title']} ({s['year']}) — {authors}")
        lines.append(f"Abstract: {abstract}")
    lines.append("")
    lines.append("Produce the JSON review now.")
    return "\n".join(lines)


def _fallback_synthesis(sources: List[Dict]) -> Dict:
    """Non-LLM grounded synthesis: one claim per paper from its abstract."""
    synthesis = []
    for s in sources[:4]:
        first = (s["abstract"].split(". ")[0] if s["abstract"] else s["title"]).strip()
        synthesis.append({"text": f"{first}.", "source_ids": [s["id"]]})
    return {
        "synthesis": synthesis,
        "gaps": [
            "Automated gap analysis needs a running local model (Ollama offline); "
            "showing retrieved literature with grounded extractive claims only.",
        ],
        "open_questions": [],
        "key_methods": [],
    }


def _enforce_grounding(synthesis: List[Dict], sources: List[Dict]) -> Tuple[List[Dict], int]:
    """Drop claims that cite a paper we did not retrieve. Returns (kept, dropped)."""
    valid_ids = {s["id"] for s in sources}
    text_by_id = {s["id"]: _word_set(s["title"] + " " + s["abstract"]) for s in sources}
    kept: List[Dict] = []
    dropped = 0
    for claim in synthesis:
        ids = [i for i in claim.get("source_ids", []) if i in valid_ids]
        if not ids:
            dropped += 1  # fabricated / missing citation -> reject
            continue
        # Soft check: does any cited paper share vocabulary with the claim?
        claim_words = _word_set(claim.get("text", ""))
        supported = any(claim_words & text_by_id[i] for i in ids)
        claim["source_ids"] = ids
        claim["grounding"] = "supported" if supported else "weak"
        kept.append(claim)
    return kept, dropped


def run_literature_review(
    project: ResearchProject, version: int
) -> Tuple[AgentOutput, AgentStep, str]:
    topic = project.topic
    index = len(project.steps)
    n = max(1, min(getattr(project, "num_papers", 5) or 5, 25))
    memory_events: List[MemoryEvent] = []

    # ---- 1. Search arXiv (real tool call) ----
    t0 = time.time()
    try:
        papers = search_arxiv(topic, limit=n)
        search_ok, search_err = True, None
    except ArxivError as exc:
        papers, search_ok, search_err = [], False, str(exc)
    search_ms = int((time.time() - t0) * 1000)

    # Assign short, citeable ids S1..Sn and remember the mapping.
    for i, p in enumerate(papers, start=1):
        p["id"] = f"S{i}"

    tool_call = ToolCall(
        name="search_arxiv",
        args={"query": topic, "limit": n},
        result=[{"id": p["id"], "arxiv_id": p["arxiv_id"], "title": p["title"],
                 "year": p["year"], "url": p["url"]} for p in papers],
        latency_ms=search_ms,
        ok=search_ok,
        error=search_err,
    )
    memory_events.append(MemoryEvent(
        tier="long_term", op="write",
        detail={"embedded_sources": [p["id"] for p in papers]},
    ))

    # Sources we expose on the artifact (with real links).
    sources_out = [{
        "id": p["id"], "arxiv_id": p["arxiv_id"], "title": p["title"],
        "authors": p["authors"], "year": p["year"], "url": p["url"],
    } for p in papers]

    # ---- Honest failure handling (§4) ----
    if not search_ok:
        step = AgentStep(
            project_id=project.id, agent="literature_review", index=index,
            system_prompt=SYSTEM_PROMPT,
            injected_context={"topic": topic, "error": search_err},
            output_schema="LiteratureReview",
            plan="Search arXiv for the topic.",
            tool_calls=[tool_call], memory_events=memory_events,
            produced_version=version,
        )
        out = AgentOutput(
            agent="literature_review", stage="lit_review", version=version,
            confidence=0.0, mocked=False, produced_from_version=version,
            reasoning_summary=f"arXiv search failed — {search_err}. Retry when online.",
            data={"sources": [], "synthesis": [], "gaps": [], "error": search_err},
        )
        return out, step, "failed"

    if len(papers) == 0:
        step = AgentStep(
            project_id=project.id, agent="literature_review", index=index,
            system_prompt=SYSTEM_PROMPT,
            injected_context={"topic": topic, "note": "0 papers found"},
            output_schema="LiteratureReview",
            plan="Search arXiv for the topic.",
            tool_calls=[tool_call], memory_events=memory_events,
            produced_version=version,
        )
        out = AgentOutput(
            agent="literature_review", stage="lit_review", version=version,
            confidence=0.0, mocked=False, produced_from_version=version,
            reasoning_summary="No papers found. Broaden or rephrase the topic.",
            data={"sources": [], "synthesis": [], "gaps": [],
                  "needs_input": "No papers found — broaden the topic or add seed papers."},
        )
        return out, step, "needs_input"

    # ---- 2. Synthesize (LLM if available, else fallback) ----
    user_prompt = _build_user_prompt(topic, papers)
    used_llm = False
    llm_model = llm.OLLAMA_MODEL
    in_tok = out_tok = 0
    tps = 0.0

    if llm.available():
        result = llm.generate(user_prompt, system=SYSTEM_PROMPT, json_mode=True)
        if result.ok:
            try:
                parsed = json.loads(result.text)
                synthesis = parsed.get("synthesis", [])
                gaps = _as_str_list(parsed.get("gaps"))
                open_questions = _as_str_list(parsed.get("open_questions"))
                key_methods = _as_str_list(parsed.get("key_methods"))
                used_llm = True
                in_tok, out_tok, tps = (
                    result.input_tokens, result.output_tokens, result.tokens_per_sec)
            except json.JSONDecodeError:
                parsed = _fallback_synthesis(papers)
                synthesis, gaps = parsed["synthesis"], parsed["gaps"]
                open_questions, key_methods = parsed["open_questions"], parsed["key_methods"]
        else:
            parsed = _fallback_synthesis(papers)
            synthesis, gaps = parsed["synthesis"], parsed["gaps"]
            open_questions, key_methods = parsed["open_questions"], parsed["key_methods"]
    else:
        parsed = _fallback_synthesis(papers)
        synthesis, gaps = parsed["synthesis"], parsed["gaps"]
        open_questions, key_methods = parsed["open_questions"], parsed["key_methods"]

    memory_events.append(MemoryEvent(
        tier="working", op="write",
        detail={"artifact": "LiteratureReview", "version": version},
    ))

    # ---- 3. Grounding enforcement ----
    synthesis, dropped = _enforce_grounding(synthesis, papers)

    # ---- 4. Build trace + output ----
    mode = f"Ollama ({llm_model})" if used_llm else "extractive fallback (no LLM)"
    step = AgentStep(
        project_id=project.id, agent="literature_review", index=index,
        system_prompt=SYSTEM_PROMPT,
        injected_context={
            "topic": topic,
            "synthesis_mode": mode,
            "papers_retrieved": [f"{p['id']}: {p['title']}" for p in papers],
            "prompt_sent": user_prompt,
        },
        tool_schemas=[{
            "name": "search_arxiv",
            "description": "Search arXiv for real papers.",
            "parameters": {"query": "str", "limit": "int"},
        }],
        output_schema="LiteratureReview",
        plan=("1) Search arXiv. 2) Read abstracts. 3) Synthesize grounded claims "
              f"via {mode}. 4) Enforce grounding (dropped {dropped} ungrounded claim(s))."),
        tool_calls=[tool_call],
        memory_events=memory_events,
        input_tokens=in_tok, output_tokens=out_tok, tokens_per_sec=tps,
        produced_version=version,
    )
    confidence = round(min(0.9, 0.4 + 0.1 * len(synthesis)), 2)
    out = AgentOutput(
        agent="literature_review", stage="lit_review", version=version,
        confidence=confidence, mocked=False, produced_from_version=version,
        confidence_breakdown={
            "papers_found": min(1.0, len(papers) / max(1, n)),
            "grounded_claims": min(1.0, len(synthesis) / 4),
        },
        reasoning_summary=(
            f"Retrieved {len(papers)} real arXiv papers. Synthesis via {mode}. "
            f"Grounding enforcement dropped {dropped} ungrounded claim(s)."
        ),
        data={
            "sources": sources_out,
            "synthesis": synthesis,
            "gaps": gaps,
            "open_questions": open_questions,
            "key_methods": key_methods,
            "synthesis_mode": mode,
            "dropped_claims": dropped,
        },
    )
    return out, step, "awaiting_approval"
