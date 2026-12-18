"""Scenarios 2 and 5 through the LIVE Applink client, against hSenid's validating mock Applink.

The mock (scripts/mock-applink.mjs in hSenid's Applink skill) checks every request body against the
published contract and answers with the published sample responses. It is proprietary, so it is not
copied into this repo: install the skill and, if it is not in ~/.claude/skills/applink, set
APPLINK_MOCK_DIR. Without it (or without Node.js) these tests are skipped.

Inbound messages are posted in Applink's real callback format (tel: addresses, requestId, applicationId).
"""
import json
import os
import shutil
import socket
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.conftest import sign_in

from app import config
from app.applink.client import to_tel
from app.db.models import Charge
from app.db.session import session
from app.main import app

APP_ID, API_KEY = "APP_000001", "test-api-key"
VD, PATIENT, SON = "01710000001", "01710000002", "01710000003"
MOCK = Path(os.environ.get("APPLINK_MOCK_DIR", Path.home() / ".claude/skills/applink")) / "scripts/mock-applink.mjs"


@pytest.fixture
def mock_applink(monkeypatch):
    if not MOCK.exists() or not shutil.which("node"):
        pytest.skip(f"Applink skill mock not found at {MOCK} (set APPLINK_MOCK_DIR) or Node.js missing")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "APPLINK_APP_ID": APP_ID, "APPLINK_PASSWORD": API_KEY}  # the mock's own variable names
    proc = subprocess.Popen(["node", str(MOCK), "--port", str(port), "--quiet", "--strict-credentials"], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(f"{base}/__report", timeout=1)
            break
        except OSError:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail("mock Applink did not start")
    for name, value in {"APPLINK_BASE_URL": base, "APPLINK_APP_ID": APP_ID,
                        "APPLINK_API_KEY": API_KEY}.items():
        monkeypatch.setattr(config, name, value)

    def report():
        return json.load(urllib.request.urlopen(f"{base}/__report", timeout=5))

    yield report
    proc.terminate()
    proc.wait(timeout=5)


@pytest.fixture
def api(fresh_db, mock_applink, monkeypatch):
    with TestClient(app, base_url="https://testserver") as c:
        # Start as an isolated demo, then exercise the HTTP client against loopback only.
        assert config.APPLINK_BASE_URL.startswith("http://127.0.0.1:")
        monkeypatch.setattr(config, "APPLINK_MODE", "live")
        yield sign_in(c)


def mo_sms(api, phone, text):
    """An SMS from a phone, in Applink's MO callback format."""
    body = {"version": "1.0", "applicationId": APP_ID, "sourceAddress": to_tel(phone), "message": text,
            "requestId": uuid.uuid4().hex, "encoding": "0"}
    assert api.post("/applink/sms/receive", json=body).json()["statusCode"] == "S1000"


def sent(report, service, to=None):
    """Bodies of every request of one kind our live client sent to the mock (optionally to one phone)."""
    out = []
    for r in report():
        body = json.loads(r["body"])
        addr = body.get("destinationAddresses", [body.get("destinationAddress") or body.get("subscriberId")])
        if r["service"] == service and (to is None or to_tel(to) in addr):
            out.append(body)
    return out


def assert_contract_ok(report):
    bad = [(r["service"], r["problems"]) for r in report() if r["verdict"] != "OK"]
    assert not bad, bad
    assert all(json.loads(r["body"])["password"] == API_KEY for r in report())


def charge_state():
    with session() as s:
        c = s.query(Charge).order_by(Charge.id.desc()).first()
        return c.status, c.external_trx_id


def approve_and_pay(api, report):
    case = api.get("/cases").json()[0]
    assert api.post(f"/cases/{case['id']}/approve", json={}).status_code == 200
    start = sent(report, "caas-otp-generation", VD)[-1]
    assert start["amount"] == "10.00" and start["Currency"] == "BDT" and start["paymentInstrumentName"]
    assert charge_state()[0] == "otp_sent"
    mo_sms(api, VD, "PAY 123456")  # the OTP Applink sent to the village doctor
    verify = sent(report, "caas-otp-verify")[-1]
    assert verify["otp"] == "123456" and verify["sourceAddress"] == to_tel(VD) and verify["referenceNo"]
    assert charge_state()[0] == "verified"  # live mode: not paid until Applink's charging notification
    trx = charge_state()[1]
    note = {"timeStamp": "15-Nov-2023 11:55", "TotalAmount": "10.00", "externalTrxId": trx, "balanceDue": "0",
            "statusDetail": "Request was Successfully processed, Due amount fully paid.", "currency": "BDT",
            "version": "1.0", "internalTrxId": "9111511550014764", "paidAmount": "10.00",
            "referenceId": "8801422222550170004932307900016", "statusCode": "S1000"}
    api.post("/applink/caas/charging-notification", json={**note, "applicationId": APP_ID})
    assert charge_state()[0] == "settled"
    return case


def test_live_scenario2_amber(api, mock_applink):
    report = mock_applink
    mo_sms(api, VD, "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa")
    assert "AMBER" in sent(report, "sms-send", VD)[-1]["message"]
    approve_and_pay(api, report)
    texts = [b["message"] for b in sent(report, "sms-send", VD)]
    assert any("approve korechen" in t and "Moxacil" in t for t in texts)
    assert any("grohon holo" in t for t in texts)
    assert_contract_ok(report)


def test_live_scenario5_kemon_achen(api, mock_applink):
    report = mock_applink
    mo_sms(api, VD, "mohila 68 matha ghora matha betha BP 170/100 dibo amlodipine 5mg")
    approve_and_pay(api, report)

    mo_sms(api, VD, f"KA {PATIENT} {SON} Rahima")
    assert sent(report, "otp-request", PATIENT)  # consent OTP through Applink
    mo_sms(api, PATIENT, "123564")
    assert sent(report, "otp-verify")
    assert any("Kemon Achen" in b["message"] for b in sent(report, "sms-send", SON))  # family welcome
    mo_sms(api, VD, "DISP OK")

    api.post("/demo/advance", json={"hours": 24})
    reminder = sent(report, "sms-send", PATIENT)[-1]
    assert reminder["encoding"] == "240" and "amlodipine" in reminder["message"]  # Flash SMS
    mo_sms(api, PATIENT, "3")
    api.post("/demo/advance", json={"hours": 24})
    mo_sms(api, PATIENT, "2")
    assert "1 matha ghora" in sent(report, "sms-send", PATIENT)[-1]["message"]
    mo_sms(api, PATIENT, "1")
    assert "matha ghora" in sent(report, "sms-send", SON)[-1]["message"]
    assert "matha ghora" in sent(report, "sms-send", VD)[-1]["message"]

    summary = api.post("/kemon/summary", json={"patient_phone": PATIENT}).json()["text"]
    assert sent(report, "sms-send", SON)[-1]["message"] == summary

    session_id = "1330929317043"
    for op, text in (("mo-init", "*213#"), ("mo-cont", "1")):  # USSD: "Amar oshudh"
        api.post("/applink/ussd/receive", json={
            "version": "1.0", "applicationId": APP_ID, "message": text, "requestId": uuid.uuid4().hex,
            "sessionId": session_id, "ussdOperation": op, "sourceAddress": to_tel(PATIENT), "encoding": "440"})
    screens = sent(report, "ussd-send", PATIENT)
    assert screens[-1]["ussdOperation"] == "mt-fin" and "amlodipine" in screens[-1]["message"].lower()
    assert all(b["encoding"] == "440" and b["sessionId"] == session_id for b in screens)
    assert_contract_ok(report)


def test_live_rejects_callbacks_for_another_app(api):
    body = {"version": "1.0", "applicationId": "APP_999999", "sourceAddress": to_tel(VD), "message": "hi",
            "requestId": uuid.uuid4().hex, "encoding": "0"}
    assert api.post("/applink/sms/receive", json=body).status_code == 401
