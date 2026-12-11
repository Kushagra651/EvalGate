"""Free-tier LLM client supporting Google Gemini API (primary) and Groq (fallback)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass
class LLMResponse:
    content: dict[str, Any]
    provider: str
    tokens_in: int
    tokens_out: int


async def call_llm_json(system_prompt: str, user_prompt: str) -> LLMResponse | None:
    """Call Gemini 2.5 Flash (free tier) or fall back to Groq Llama 3.3 70B, returning parsed JSON."""
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            return await _call_gemini(gemini_key, system_prompt, user_prompt)
        except Exception:
            pass

    groq_key = os.getenv("GROQ_API_KEY")
    if groq_key:
        try:
            return await _call_groq(groq_key, system_prompt, user_prompt)
        except Exception:
            pass

    return None


async def _call_gemini(api_key: str, system_prompt: str, user_prompt: str) -> LLMResponse:
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()

    text = data["candidates"][0]["content"]["parts"][0]["text"]
    usage = data.get("usageMetadata", {})
    return LLMResponse(
        content=json.loads(text),
        provider=f"gemini:{model}",
        tokens_in=int(usage.get("promptTokenCount", 0)),
        tokens_out=int(usage.get("candidatesTokenCount", 0)),
    )


async def _call_groq(api_key: str, system_prompt: str, user_prompt: str) -> LLMResponse:
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()

    text = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})
    return LLMResponse(
        content=json.loads(text),
        provider=f"groq:{model}",
        tokens_in=int(usage.get("prompt_tokens", 0)),
        tokens_out=int(usage.get("completion_tokens", 0)),
    )
