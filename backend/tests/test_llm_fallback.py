import httpx
import pytest

from app import config
from app.ai import llm, quota
from app.ai.extract import extract

OPENAI = "https://api.openai.com/v1/chat/completions"
GEMINI_OK = {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}


@pytest.fixture
def chain(monkeypatch):
    """OpenAI first, Gemini when OpenAI's daily limit is reached; the network is faked."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(config, "LLM_MODEL", "gpt-6-luna")
    monkeypatch.setattr(config, "LLM_FALLBACK", "gemini")
    monkeypatch.setattr(quota.time, "sleep", lambda _: None)
    for state in (quota.calls, quota.cache, quota.paused):
        state.clear()
    calls = []
    monkeypatch.setattr(httpx, "post", lambda url, json, **_: calls.append(url) or answer(url, json))
    yield calls
    for state in (quota.calls, quota.cache, quota.paused):
        state.clear()


def answer(url, body):
    request = httpx.Request("POST", url)
    if url == OPENAI:
        if "luna" in body["model"] and "sugar" in body["messages"][-1]["content"]:
            return httpx.Response(429, request=request, json={"error": {"code": "insufficient_quota"}})
        return httpx.Response(200, request=request, json={"choices": [{"message": {"content": "{}"}}]})
    return httpx.Response(200, request=request, json=GEMINI_OK)


def test_openai_answers_first(chain):
    x, info = extract("mohila 50 jor 2 din")
    assert info.source == "llm" and info.provider == "openai" and info.model == "gpt-6-luna"
    assert chain == [OPENAI]


def test_gemini_takes_over_when_openai_quota_is_gone_and_openai_rests(chain):
    _, info = extract("sugar 9 jor")
    assert info.source == "llm" and info.provider == "gemini"
    assert chain[0] == OPENAI and "generativelanguage" in chain[1]
    chain.clear()
    _, info = extract("mohila 50 jor 2 din")  # OpenAI is paused: straight to Gemini, no wasted call
    assert info.provider == "gemini" and all("generativelanguage" in u for u in chain)


def test_our_own_daily_cap_for_openai_also_switches(chain, monkeypatch):
    monkeypatch.setenv("LLM_RPD_OPENAI", "1")
    assert extract("mohila 50 jor 2 din")[1].provider == "openai"
    assert extract("chele 3 bochor jor")[1].provider == "gemini"


def test_free_gemini_is_never_the_fallback_outside_the_sandbox(chain, monkeypatch):
    monkeypatch.setattr(config, "SANDBOX", False)
    assert llm.providers() == ["openai"]
    _, info = extract("sugar 9 jor")
    assert info.source == "fallback"  # rules-only reading, never free Gemini with real data
