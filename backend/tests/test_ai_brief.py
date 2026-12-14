import re
import pytest
import httpx
from fastapi.testclient import TestClient

from app import config
from app.ai import llm, quota, knowledge
from app.ai.evaluate import evaluate
from app.ai.extract import extract
from app.main import app
from app.kemon_achen.followup import rising
from app.signals import recent_rise, seasonal_rise
from tests.conftest import sign_in, SANDBOX_ADMIN
from tests.test_kemon_achen import VD, PATIENT, SON, HTN, sms, inbox


def test_quota_schema_and_redaction(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_RPM", "2")
    monkeypatch.setattr(quota.time,"sleep",lambda _:None)
    calls = []
    def post(url,json,**kwargs):
        calls.append(json)
        request = httpx.Request("POST",url)
        if len(calls)==1:
            return httpx.Response(429,request=request)
        return httpx.Response(200, request=request,json={"candidates":[{"content":{"parts":[{"text":"{}"}]}}]})
    monkeypatch.setattr(httpx, "post", post)
    for _ in range(2):
        assert extract("name: Test User, 01712345678")[1].source=="llm"
    assert len(calls)==2
    assert calls[-1]["generationConfig"]["responseJsonSchema"]["properties"]["patient"]
    assert "Test User" not in str(calls) and "01712345678" not in str(calls)
    assert extract("different")[1].source=="fallback"
    monkeypatch.setattr(config, "SANDBOX", False)
    assert not llm.available()
    quota.cache.clear()
    quota.calls.clear()


def test_library_no_sibling_leaks():
    row=knowledge.index(knowledge.LIBRARY)[0][0]
    shots=knowledge.examples(row["text"])
    assert len(shots)==3 and all(not r["id"].startswith(row["family"]) for r in shots)
    run=evaluate(knowledge.index(knowledge.LIBRARY)[0])
    assert run["red"] and not run["red_misses"]


@pytest.fixture
def api(fresh_db):
    with TestClient(app,base_url="https://testserver") as c:
        yield sign_in(c)


def test_traces_and_permissions(api):
    sms(api,VD,knowledge.index(knowledge.LIBRARY)[0][4]["text"])
    case=api.get("/cases").json()[0]
    trace=api.get(f"/cases/{case['id']}").json()["trace"]
    assert trace["passages"][0]["id"]=="imci-6"
    assert trace["rules"] and trace["checker"] and trace["fallback"]
    assert api.get("/demo/decision/"+case["code"]).json()==trace
    assert api.get("/admin/activity").status_code==403
    assert api.get("/demo/ai-report").status_code==200
    sign_in(api,SANDBOX_ADMIN)
    assert api.get("/admin/activity").json()[0]==trace


def test_order_and_result(api):
    sms(api,VD,HTN)
    case=api.get("/cases").json()[0]
    assert api.post(f"/cases/{case['id']}/approve",json={"test":"bp","days":1}).is_success
    sms(api,VD,f"KA {PATIENT} {SON} Rahima")
    sms(api,PATIENT,re.search(r"OTP: (\d{4})",inbox(api,PATIENT)[-1]["text"])[1])
    sms(api,VD,"DISP OK")
    for _ in range(2):
        assert api.post("/demo/advance",json={"hours":25}).is_success
    for phone in (SON,PATIENT):
        assert sum("BP test" in m["text"] for m in inbox(api,phone))==1
    sms(api,VD,"RESULT "+case["code"]+" 123/80")
    assert api.get("/followups").json()==[{"code":case["code"],"test":"bp","result":"123/80"}]


def test_trend_and_signals():
    assert rising(list(range(100,121,3)),10)
    assert not rising([100]*14,10)
    assert not rising([1,2,3],1)
    assert recent_rise([0,1,0,0,8])["unusual"]
    assert not recent_rise([5]*5)["unusual"]
    assert not recent_rise([0,0,0,0,2])["unusual"]  # under 3 cases is noise
    assert seasonal_rise(10, [1,2,1]*2) is None  # under 3 years of history
    assert seasonal_rise(40, [5,8,6,4,9,7,6,5,8])["unusual"]  # far above this time of year
    assert not seasonal_rise(9, [5,8,6,4,9,7,6,5,8])["unusual"]  # a normal season
