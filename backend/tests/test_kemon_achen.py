"""Kemon Achen end to end through the mock Applink: scenario 5 and the escalation rules."""
import re

import pytest
from fastapi.testclient import TestClient

from tests.conftest import sign_in

from app.main import app

VD, PATIENT, SON = "01710000001", "01710000002", "01710000003"
HTN = "mohila 68 matha ghora matha betha BP 170/100 dibo amlodipine 5mg"


@pytest.fixture
def api(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        yield sign_in(c)


def sms(api, phone, text):
    assert api.post("/applink/sms/receive", json={"from": phone, "text": text}).status_code == 200


def inbox(api, phone):
    return api.get("/demo/outbox", params={"phone": phone}).json()


def ussd(api, session, phone, text):
    assert api.post("/applink/ussd/receive", json={"sessionId": session, "from": phone, "text": text}).status_code == 200
    return [m for m in inbox(api, phone) if m["session_id"] == session][-1]


def enrol(api, approve=True):
    sms(api, VD, HTN)
    case = api.get("/cases").json()[0]
    assert case["verdict"] == "AMBER"
    if approve:
        api.post(f"/cases/{case['id']}/approve", json={})
    sms(api, VD, f"KA {PATIENT} {SON} Rahima")
    otp = re.search(r"OTP: (\d{4})", inbox(api, PATIENT)[-1]["text"]).group(1)
    sms(api, PATIENT, otp)
    sms(api, VD, "DISP OK")
    return api.get("/kemon/patients").json()[0]


def test_ka_needs_a_final_plan(api):
    sms(api, VD, HTN)  # AMBER, not yet approved
    sms(api, VD, f"KA {PATIENT} {SON}")
    assert "kono final plan nei" in inbox(api, VD)[-1]["text"]


def test_scenario5_kemon_achen(api):
    p = enrol(api)
    assert p["name"] == "Rahima" and p["enrolled"] and p["family"] == [f"{SON[:3]}••••{SON[-4:]}"]  # masked on screen
    assert any("Kemon Achen" in m["text"] for m in inbox(api, SON))  # welcome
    assert "amlodipine" in inbox(api, VD)[-1]["text"]  # prescription recorded

    api.post("/demo/advance", json={"hours": 24})
    flash = inbox(api, PATIENT)[-1]
    assert flash["channel"] == "flash" and "amlodipine 1 tab (5 mg)" in flash["text"]
    sms(api, PATIENT, "3")
    assert "kheyechen" in inbox(api, PATIENT)[-1]["text"]

    api.post("/demo/advance", json={"hours": 24})
    sms(api, PATIENT, "2")
    assert "1 matha ghora" in inbox(api, PATIENT)[-1]["text"]
    sms(api, PATIENT, "1")
    assert "matha ghora" in inbox(api, SON)[-1]["text"] and "matha ghora" in inbox(api, VD)[-1]["text"]

    r = api.post("/kemon/summary", json={"patient_phone": PATIENT}).json()
    assert "Rahima" in r["text"] and inbox(api, SON)[-1]["text"] == r["text"]
    view = api.get(f"/kemon/patients/{p['id']}").json()
    assert view["adherence"]["taken"] == 1 and view["summary"]["text"] == r["text"]
    assert [c["category"] for c in view["checkins"]][:3] == ["dizziness", "unwell", "taken"]


def test_danger_answer_is_red(api):
    enrol(api)
    sms(api, PATIENT, "2")
    sms(api, PATIENT, "2")  # buke betha
    assert "999" in inbox(api, PATIENT)[-1]["text"]
    assert inbox(api, SON)[-1]["text"].startswith("Ashwas RED")


def test_two_missed_doses_alert_family(api):
    enrol(api)
    api.post("/demo/advance", json={"hours": 24})
    api.post("/demo/advance", json={"hours": 24})  # first reminder unanswered -> missed, second sent
    api.post("/demo/advance", json={"hours": 7})  # second unanswered -> missed: two in a row
    assert "2 bar" in inbox(api, SON)[-1]["text"]
    api.post("/demo/advance", json={"hours": 24})
    api.post("/demo/advance", json={"hours": 7})
    assert "2 din" in inbox(api, VD)[-1]["text"]


def test_ussd_readings_and_medicines(api):
    enrol(api)
    assert "1 Reading" in ussd(api, "s1", PATIENT, "")["text"]
    ussd(api, "s1", PATIENT, "1")
    ussd(api, "s1", PATIENT, "1")
    end = ussd(api, "s1", PATIENT, "162/96")
    assert end["ussd_op"] == "mt-fin" and "note holo" in end["text"]
    ussd(api, "s2", PATIENT, "")
    ussd(api, "s2", PATIENT, "1")
    ussd(api, "s2", PATIENT, "1")
    ussd(api, "s2", PATIENT, "165/100")  # second high reading in a week -> AMBER to village doctor
    assert "BP 165/100" in inbox(api, VD)[-1]["text"]  # 162/96 earlier counts as the first
    ussd(api, "s3", PATIENT, "")
    ussd(api, "s3", PATIENT, "1")
    ussd(api, "s3", PATIENT, "1")
    ussd(api, "s3", PATIENT, "185/120")
    assert inbox(api, SON)[-1]["text"].startswith("Ashwas RED")
    ussd(api, "s4", PATIENT, "")
    assert "amlodipine" in ussd(api, "s4", PATIENT, "2")["text"]
    assert all(m["text"].isascii() for m in inbox(api, PATIENT) if m["channel"] == "ussd")


def test_stop_ends_reminders(api):
    enrol(api)
    sms(api, SON, "STOP")
    assert "bondho" in inbox(api, SON)[-1]["text"]
    before = len(inbox(api, PATIENT))
    api.post("/demo/advance", json={"hours": 48})
    assert len(inbox(api, PATIENT)) == before
