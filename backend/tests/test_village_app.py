"""The village doctor web app runs the same pipeline as SMS, end to end."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import sign_in

VD = "01710000001"


def code_sign_in(c, phone, village=None):
    path, body = ("/auth/village-signup", {"phone": phone, **village}) if village else ("/auth/code", {"phone": phone})
    code = c.post(path, json=body).json()["sandbox_code"]
    r = c.post("/auth/verify", json={"phone": phone, "code": code, **({"village": village} if village else {})})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def vd(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        assert code_sign_in(c, VD)["role"] == "village"
        yield c


@pytest.fixture
def doctor(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        yield sign_in(c)


def test_green_case_from_the_web_then_kemon_achen(vd):
    case = vd.post("/vd/cases", json={"text": "chele 3 bochor 14kg jor 2 din 101 kashi nai, dibo napa syp 7ml 3 bar"}).json()
    assert case["verdict"] == "GREEN" and case["needs"] == "kemon_achen"
    assert any("GREEN" in m["text"] for m in case["messages"] if m["direction"] == "out")
    r = vd.post(f"/vd/cases/{case['id']}/kemon-achen", json={"patient_phone": "01710000002", "family_phone": "01710000004", "patient_name": "Rahim"})
    case = r.json()
    assert r.status_code == 200 and case["kemon_achen"] == "waiting" and case["needs"] == "dispense"
    assert vd.post(f"/vd/cases/{case['id']}/dispense", json={"given": ["aspirin"]}).status_code == 400
    case = vd.post(f"/vd/cases/{case['id']}/dispense", json={"given": [m["name"] for m in case["medicines"]]}).json()
    assert case["needs"] is None and any("prescription record holo" in m["text"] for m in case["messages"])
    assert vd.post(f"/vd/cases/{case['id']}/kemon-achen", json={"patient_phone": "01710000002", "family_phone": "01710000004"}).status_code == 409


def test_clarifying_question_is_answered_in_the_app(vd):
    case = vd.post("/vd/cases", json={"text": "chele 3 bochor jor 2 din 101 dibo napa syp"}).json()
    assert case["needs"] == "answer" and case["status"] == "clarifying"
    assert vd.post("/vd/cases", json={"text": "notun rogi"}).status_code == 409  # the open question is not swallowed
    case = vd.post(f"/vd/cases/{case['id']}/reply", json={"text": "14 kg"}).json()
    assert case["status"] != "clarifying" and case["verdict"]


def test_doctor_question_answer_fee_and_lesson(vd, doctor):
    case = vd.post("/vd/cases", json={"text": "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa"}).json()
    assert case["verdict"] == "AMBER" and case["needs"] is None
    assert vd.post(f"/vd/cases/{case['id']}/reply", json={"text": "kichu"}).status_code == 409  # nobody asked yet
    doctor.post(f"/cases/{case['id']}/ask", json={"text": "Buke tana ache?"})
    assert vd.get("/vd/cases").json()[0]["needs"] == "doctor_question"
    case = vd.post(f"/vd/cases/{case['id']}/reply", json={"text": "na, buke tana nai"}).json()
    assert case["needs"] is None
    assert doctor.get(f"/cases/{case['id']}").json()["messages"][-2]["text"] == "na, buke tana nai"
    doctor.post(f"/cases/{case['id']}/approve", json={})
    case = vd.get("/vd/cases").json()[0]
    assert case["needs"] == "pay" and any("shikkha" in m["text"] for m in case["messages"])
    assert vd.post(f"/vd/cases/{case['id']}/pay", json={"otp": "000000"}).status_code == 400
    otp = case["sandbox_otp"]  # in real use it arrives by SMS from Applink
    assert otp and otp in next(m["text"] for m in doctor.get("/demo/outbox", params={"phone": VD}).json() if m["text"].startswith("Applink OTP"))
    case = vd.post(f"/vd/cases/{case['id']}/pay", json={"otp": otp}).json()
    assert case["fee"] in ("verified", "settled") and case["needs"] == "kemon_achen" and case["sandbox_otp"] is None
    assert any("fee grohon holo" in m["text"] for m in case["messages"])
    me = vd.get("/vd/me").json()
    assert me["code"] == "VD-001" and [t["topic"] for t in me["learning"]] == ["antibiotic"]


def test_new_village_doctor_joins_from_the_web(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        me = code_sign_in(c, "01710000055", {"name": "Salma Begum", "union": "Kumarpur", "upazila": "Kumarpur"})
        assert me["role"] == "village" and me["name"] == "Salma Begum"
        assert c.get("/vd/me").json()["code"] == "VD-002"


def test_access_is_kept_apart(vd, doctor):
    assert vd.get("/cases").status_code == 403
    assert doctor.get("/vd/cases").status_code == 403
    with TestClient(app, base_url="https://testserver") as other:
        code_sign_in(other, "01710000066", {"name": "Karim Uddin", "union": "Kumarpur", "upazila": "Kumarpur"})
        case = vd.post("/vd/cases", json={"text": "chele 3 bochor 14kg jor 2 din 101 dibo napa syp 7ml 3 bar"}).json()
        assert other.post(f"/vd/cases/{case['id']}/reply", json={"text": "x y"}).status_code == 404
    with TestClient(app, base_url="https://testserver") as stranger:  # unknown numbers get no code and no account
        assert "sandbox_code" not in stranger.post("/auth/code", json={"phone": "01710000077"}).json()


def test_fifty_cases_use_batched_reads(vd):
    from sqlalchemy import event, select
    from app.db.models import Case, VillageDoctor
    from app.db.session import engine, session

    with session() as s:
        owner = s.scalar(select(VillageDoctor.id).where(VillageDoctor.phone == VD))
        s.add_all(Case(code=f"LOAD{i}", village_doctor_id=owner) for i in range(51))
        s.commit()
    reads = []

    def count_reads(conn, cursor, statement, *args):
        if statement.lstrip().upper().startswith("SELECT"):
            reads.append(1)

    event.listen(engine, "before_cursor_execute", count_reads)
    try:
        history = vd.get("/vd/cases").json()
        assert len(history) == 50 and history[0]["code"] == "LOAD50"
        assert len(reads) <= 12
    finally:
        event.remove(engine, "before_cursor_execute", count_reads)
