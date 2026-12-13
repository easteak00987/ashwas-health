"""Provider-agnostic LLM client. With no key set, `available()` is False and callers use the fallback.

Anthropic goes through the official SDK. OpenAI and Gemini are thin HTTP calls kept for the team's
choice of provider (TODO(llm-providers): verify their current request shapes and default models).
"""
import json
import os
import re
import time
from dataclasses import dataclass

import httpx
from pydantic import BaseModel

from app import config

DEFAULT_MODELS = {"anthropic": "claude-opus-5-5", "openai": "gpt-4.1-mini", "gemini": "gemini-2.5-flash"}
KEY_VARS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY"}
TIMEOUT = 25.0  # seconds; the village doctor waits for an SMS, so fail fast and fall back


# Bangladeshi mobile numbers in any common spelling: 01712345678, 8801712345678, +880 1712-345678.
PHONE_LIKE = re.compile(r"(?<!\d)(?:\+?880[\s-]?|0)1[3-9](?:[\s-]?\d){8}(?!\d)")


def redact(text: str) -> str:
    """Remove phone numbers. Every prompt passes through this; callers must not put names in prompts."""
    return PHONE_LIKE.sub("[phone]", text or "")


@dataclass
class Meta:
    provider: str
    model: str
    latency_ms: int
    ok: bool
    error: str = ""


def provider() -> str:
    """Configured provider if its key is set, else the first provider that has a key, else ''."""
    chosen = config.LLM_PROVIDER
    if os.getenv(KEY_VARS.get(chosen, ""), "").strip():
        return chosen
    return next((p for p, var in KEY_VARS.items() if os.getenv(var, "").strip()), "")


def available() -> bool:
    return bool(provider())


def model() -> str:
    return config.LLM_MODEL or DEFAULT_MODELS.get(provider(), "")


def _key(p: str) -> str:
    return os.getenv(KEY_VARS[p], "").strip()


def complete_json(system: str, user: str, schema: type[BaseModel]) -> tuple[BaseModel | None, Meta]:
    """Structured output validated against a Pydantic model. Returns (None, meta) on any failure."""
    p, m, t0 = provider(), model(), time.perf_counter()
    user = redact(user)
    try:
        if p == "anthropic":
            import anthropic

            r = anthropic.Anthropic(api_key=_key(p), timeout=TIMEOUT, max_retries=1).messages.parse(
                model=m, max_tokens=4000, system=system,
                messages=[{"role": "user", "content": user}],
                output_format=schema, output_config={"effort": "low"},
            )
            if r.stop_reason == "refusal" or r.parsed_output is None:
                raise ValueError(f"no parsed output (stop_reason={r.stop_reason})")
            out = r.parsed_output
        else:
            text = _http_text(p, m, system + "\nReply with JSON only, matching this schema:\n"
                              + json.dumps(schema.model_json_schema()), user, json_mode=True)
            out = schema.model_validate_json(text)
        return out, Meta(p, m, _ms(t0), True)
    except Exception as e:  # any provider failure -> caller falls back to rules/templates
        return None, Meta(p, m, _ms(t0), False, f"{type(e).__name__}: {e}"[:300])


def complete_text(system: str, user: str, max_tokens: int = 600) -> tuple[str | None, Meta]:
    p, m, t0 = provider(), model(), time.perf_counter()
    user = redact(user)
    try:
        if p == "anthropic":
            import anthropic

            r = anthropic.Anthropic(api_key=_key(p), timeout=TIMEOUT, max_retries=1).beta.messages.create(
                model=m, max_tokens=max_tokens, system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"effort": "low"},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            )
            if r.stop_reason == "refusal":
                raise ValueError("refusal")
            text = "".join(b.text for b in r.content if b.type == "text")
        else:
            text = _http_text(p, m, system, user, json_mode=False)
        return text.strip(), Meta(p, m, _ms(t0), True)
    except Exception as e:
        return None, Meta(p, m, _ms(t0), False, f"{type(e).__name__}: {e}"[:300])


def _http_text(p: str, m: str, system: str, user: str, json_mode: bool) -> str:
    if p == "openai":
        body = {"model": m, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        r = httpx.post("https://api.openai.com/v1/chat/completions", json=body, timeout=TIMEOUT,
                       headers={"Authorization": f"Bearer {_key(p)}"})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    if p == "gemini":
        body = {"system_instruction": {"parts": [{"text": system}]}, "contents": [{"parts": [{"text": user}]}]}
        if json_mode:
            body["generationConfig"] = {"responseMimeType": "application/json"}
        r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                       json=body, timeout=TIMEOUT, headers={"x-goog-api-key": _key(p)})
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    raise RuntimeError(f"unknown provider {p!r}")


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)
