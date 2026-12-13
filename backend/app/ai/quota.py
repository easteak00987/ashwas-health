"""Rolling per-process quota. Only sandbox payloads can enter the memory cache."""
import hashlib
import json
import threading
import time
from collections import defaultdict, deque
import httpx
from app import config

calls = defaultdict(deque)
cache = {}
lock = threading.Lock()


class Exhausted(Exception):
    pass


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
            history = calls[provider]
            while history and history[0] <= now - 86400:
                history.popleft()
            if (len(history) >= int(config.env("LLM_RPD", "20")) or
                    sum(t > now - 60 for t in history) >= int(config.env("LLM_RPM", "5")) or now >= deadline):
                raise Exhausted
            history.append(now)
        try:
            value = send(*args, deadline - now)
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 429 or attempt == 2:
                raise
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
