"""Rolling per-process quota. Only sandbox payloads can enter the memory cache."""
import hashlib
import json
import threading
import time
from collections import defaultdict, deque
import httpx
from app import config

calls = defaultdict(deque)
paused = {}  # provider -> monotonic time it may be tried again, after it said its daily quota is gone
PAUSE = 3600  # shortcut: retry hourly rather than reading the provider's reset time; fine while limits are daily
cache = {}
lock = threading.Lock()


class Exhausted(Exception):
    pass


def limit(name, provider, default):
    """Per-provider override (LLM_RPD_OPENAI) before the shared value (LLM_RPD)."""
    return int(config.env(f"{name}_{provider.upper()}") or config.env(name, default))


def out_of_quota(error):
    """A 429 that waiting will not fix: no credit left, or the per-day limit."""
    body = error.response.text.lower()
    return "insufficient_quota" in body or "per day" in body or ("quota" in body and "exceeded" in body)


def request(provider, model, system, user, structured, schema, send):
    if provider == "gemini" and config.GEMINI_FREE and not config.SANDBOX:
        raise Exhausted
    args = provider, model, system, user, structured, schema
    key = hashlib.sha256(json.dumps(args).encode()).digest()
    deadline = time.monotonic() + 25
    for attempt in range(3):
        with lock:
            now = time.monotonic()
            if config.SANDBOX and key in cache:
                return cache[key]
            if paused.get(provider, 0) > now:
                raise Exhausted
            history = calls[provider]
            while history and history[0] <= now - 86400:
                history.popleft()
            if (len(history) >= limit("LLM_RPD", provider, "20") or
                    sum(t > now - 60 for t in history) >= limit("LLM_RPM", provider, "5") or now >= deadline):
                raise Exhausted
            history.append(now)
        try:
            value = send(*args, deadline - now)
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 429:
                raise
            if out_of_quota(error) or attempt == 2:
                with lock:
                    paused[provider] = time.monotonic() + PAUSE
                raise Exhausted from None
            delay = max(2**attempt, float(error.response.headers.get("retry-after", "0")))
            if time.monotonic() + delay >= deadline:
                raise Exhausted from None
            time.sleep(delay)
            continue
        if structured:
            from app.ai.schema import Extraction
            if schema.get("title") == "Extraction":
                Extraction.model_validate_json(value)
            else:
                json.loads(value)
        if config.SANDBOX:
            with lock:
                if len(cache) >= 512:
                    cache.pop(next(iter(cache)))
                cache[key] = value
        return value
