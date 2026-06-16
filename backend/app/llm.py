"""LLM provider abstraction — local & free via Ollama, with graceful fallback.

If Ollama is running (default http://localhost:11434) we use it. If not, callers
fall back to a non-LLM path so the demo still works with REAL papers + links.
Swapping to a free hosted API (Groq/Gemini) later means only editing this file.

Stdlib-only (urllib) to avoid extra dependencies.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from dataclasses import dataclass
from typing import Optional

# For local testing, you can run Ollama with `ollama serve` and `ollama pull llama3.1:8b`
#OLLAMA_URL = os.environ.get("CSRA_OLLAMA_URL", "http://localhost:11434")
#OLLAMA_MODEL = os.environ.get("CSRA_OLLAMA_MODEL", "llama3.1:8b")
#LLM_DISABLED = os.environ.get("CSRA_LLM_DISABLE") == "1"

OLLAMA_URL = os.environ.get("CSRA_OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("CSRA_OLLAMA_MODEL", "qwen3:8b")
LLM_DISABLED = os.environ.get("CSRA_LLM_DISABLE") == "1"


@dataclass
class LLMResult:
    text: str
    ok: bool
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    tokens_per_sec: float = 0.0
    error: Optional[str] = None


def available() -> bool:
    """Quick check: is an Ollama server reachable?"""
    if LLM_DISABLED:
        return False
    try:
        req = urllib.request.Request(f"{OLLAMA_URL}/api/tags")
        with urllib.request.urlopen(req, timeout=2.0):
            return True
    except Exception:
        return False


def generate(prompt: str, system: str = "", json_mode: bool = True,
             timeout: float = 120.0) -> LLMResult:
    """Call Ollama's /api/generate and return text + token accounting."""
    if LLM_DISABLED:
        return LLMResult(text="", ok=False, model=OLLAMA_MODEL, error="LLM disabled")

    body = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "system": system,
        "stream": False,
        "options": {"temperature": 0.2},
    }
    if json_mode:
        body["format"] = "json"
    # Qwen3 is a hybrid "thinking" model; disable thinking so it returns clean
    # JSON instead of a <think>…</think> preamble.
    if "qwen3" in OLLAMA_MODEL.lower():
        body["think"] = False

    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read())
    except Exception as exc:
        return LLMResult(text="", ok=False, model=OLLAMA_MODEL, error=str(exc))

    eval_count = int(payload.get("eval_count", 0))
    eval_dur_ns = int(payload.get("eval_duration", 0)) or 1
    tps = eval_count / (eval_dur_ns / 1e9) if eval_dur_ns else 0.0
    return LLMResult(
        text=payload.get("response", ""),
        ok=True,
        model=OLLAMA_MODEL,
        input_tokens=int(payload.get("prompt_eval_count", 0)),
        output_tokens=eval_count,
        tokens_per_sec=round(tps, 1),
    )
