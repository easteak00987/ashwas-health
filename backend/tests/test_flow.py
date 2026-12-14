"""End-to-end: SMS in through the mock Applink webhook, replies out through the outbox."""
import pytest
from fastapi.testclient import TestClient

from tests.conftest import sign_in

from app.main import app

VD = "01710000001"
FAMILY = "01710000004"


@pytest.fixture
def api(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        yield sign_in(c)


def sms(api, phone, text):
    r = api.post("/applink/sms/receive", json={"sourceAddress": f"tel:88{phone}", "message": text})
    assert r.status_code == 200 and r.json()["statusCode"] == "S1000"


def inbox(api, phone, after=0):
    return [m for m in api.get("/demo/outbox", params={"phone": phone, "after_id": after}).json()]


def last_case(api):
    return api.get("/cases").json()[0]


def test_scenario1_green(api):
    sms(api, VD, "chele 3 bochor 14kg jor 2 din 101 kashi nai, dibo napa syp 7ml 3 bar")
    msgs = inbox(api, VD)
    assert "GREEN" in msgs[0]["text"] and "7 ml" in msgs[0]["text"]
    assert msgs[1]["text"].startswith("Kemon Achen chalu")
    assert last_case(api)["status"] == "green"


def test_scenario2_amber_then_doctor_approves(api):
    sms(api, VD, "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa")
    first = inbox(api, VD)
    assert len(first) == 1 and "Doctor dekhchen" in first[0]["text"]
    case = last_case(api)
    assert case["verdict"] == "AMBER" and case["status"] == "amber_pending"
    detail = api.get(f"/cases/{case['id']}").json()
    assert "AMBER_PNEUMONIA_WRONG_ANTIBIOTIC" in {h["id"] for h in detail["rule_hits"]}
    assert "amoxicillin" in detail["draft_reply"].lower() and "zimax" not in detail["draft_reply"].lower()
    assert any(t.startswith("Moxacil") for t in detail["plan_text"])
    r = api.post(f"/cases/{case['id']}/approve", json={})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    final = inbox(api, VD, first[-1]["id"])
    assert "approve korechen" in final[0]["text"]
    assert api.post(f"/cases/{case['id']}/approve", json={}).status_code == 409
    kinds = {a["kind"] for a in api.get("/audit", params={"case_id": case["id"]}).json()}
    assert {"sms_in", "sms_out", "llm", "rule", "doctor"} <= kinds


def test_scenario3_red_alerts_family(api):
    sms(api, VD, f"chele 2 bochor khichuni, kichu khete parche na. baba {FAMILY}")
    msg = inbox(api, VD)[0]["text"]
    assert "RED" in msg and "999" in msg and "Kumarpur Upazila Health Complex" in msg
    assert "999" in inbox(api, FAMILY)[0]["text"]
    case = last_case(api)
    assert case["verdict"] == "RED"
    assert api.get(f"/r/{case['code']}").status_code == 404  # the short case code is not the link
    link = next(m["text"] for m in inbox(api, VD) if "/r/" in m["text"])
    token = link.rsplit("/r/", 1)[1]
    assert len(token) >= 22  # 128 bits, URL-safe
    ref = api.get(f"/r/{token}").json()
    assert ref["facility"]["type"] == "Upazila Health Complex" and ref["facility"]["phone"]  # the hospital's public number, to tap
    assert FAMILY not in str(ref) and VD not in str(ref)


def test_scenario4_duplicate(api):
    sms(api, VD, "purush 35 jor 2 din dibo napa 500 + ace 500")
    detail = api.get(f"/cases/{last_case(api)['id']}").json()
    assert detail["verdict"] == "AMBER"
    assert any("same medicine twice" in n for n in detail["notes"])


def test_clarifying_question_then_answer(api):
    sms(api, VD, "meye 2 bochor jor kashi dibo napa syp")
    q = inbox(api, VD)
    assert "ojon" in q[-1]["text"]
    sms(api, VD, "11")
    q2 = inbox(api, VD, q[-1]["id"])
    assert "shash" in q2[-1]["text"]
    sms(api, VD, "45")
    case = last_case(api)
    assert case["verdict"] == "AMBER" and case["patient"]["weight_kg"] == 11


def test_red_is_never_delayed_by_missing_data(api):
    sms(api, VD, "baccha khichuni hocche")
    assert "RED" in inbox(api, VD)[0]["text"]


def test_registration_and_unknown_sender(api):
    sms(api, "01799999999", "hello")
    assert "REG" in inbox(api, "01799999999")[0]["text"]
    sms(api, "01799999999", "REG Selina Akter Charghat")
    assert "VD-002" in inbox(api, "01799999999")[-1]["text"]


def test_signals_counts_symptoms_this_week(api):
    sms(api, "01710000001", "purush 35 jor 2 din dibo napa 500 + ace 500")
    data = api.get("/signals").json()
    assert len(data["windows"]) == 5
    fever = next(x for x in data["symptoms"] if x["name"] == "fever")
    assert fever["counts"][4] >= 1 and sum(fever["unions"].values()) == fever["counts"][4]


def test_signals_flag_a_sudden_rise_in_one_union(api):
    sms(api, "01710000001", "purush 30 jor 2 din dibo napa 500")
    sms(api, "01710000001", "purush 30 jor 2 din dibo napa 500")  # the same SMS again is not a second patient
    sms(api, "01710000001", "purush 41 jor 2 din dibo napa 500")
    assert not any("shotorkota" in m["text"] for m in inbox(api, "01710000001"))
    sms(api, "01710000001", "purush 52 jor 2 din dibo napa 500")
    warned = [m for m in inbox(api, "01710000001") if "shotorkota" in m["text"]]
    assert len(warned) == 1 and "3 jon jor er rogi" in warned[0]["text"]
    sms(api, "01710000001", "purush 60 jor 2 din dibo napa 500")  # still unusual: no second SMS the same week
    assert sum("shotorkota" in m["text"] for m in inbox(api, "01710000001")) == 1
    fever = next(x for x in api.get("/signals").json()["symptoms"] if x["name"] == "fever")
    union, = fever["unusual"]
    signal = fever["signals"][0]
    assert signal["union"] == union and signal["recent"]["count"] >= 3
    assert signal["seasonal"] is None  # no earlier years in a new install: the recent check alone decides


def test_signals_ignore_growth_in_users(fresh_db):
    """More village doctors in a union raise every count; only a bigger share of one symptom is a signal."""
    from datetime import timedelta
    from app import clock, signals
    from app.db.models import Case, VillageDoctor
    from app.db.session import session
    with session() as s:
        vd = VillageDoctor(code="VD-T01", name="T", phone="01710009999", union="Testpur", upazila="X")
        s.add(vd)
        s.flush()
        now = clock.now()
        def add(days_ago, symptom, n):
            for i in range(n):
                s.add(Case(code=f"T{days_ago}{symptom[:2]}{i}", village_doctor_id=vd.id, raw_text=f"{days_ago} {symptom} {i}",
                           extraction={"symptoms": [{"name": symptom}]}, created_at=now - timedelta(days=days_ago)))
        for days_ago in (8, 15, 22, 29):  # half fever, half cough, one case each a week
            add(days_ago, "fever", 1)
            add(days_ago, "cough", 1)
        add(1, "fever", 5)  # five times the users, the same mix
        add(1, "cough", 5)
        s.flush()
        assert signals.compute(s)["symptoms"][0]["signals"] == []
        add(2, "fever", 6)  # now fever is most of the cases
        s.flush()
        fever = next(x for x in signals.compute(s)["symptoms"] if x["name"] == "fever")
        assert fever["unusual"] == ["Testpur"]


def test_doctor_asks_the_village_doctor_before_deciding(api):
    sms(api, VD, "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa")
    case = last_case(api)
    start = inbox(api, VD)[-1]["id"]
    r = api.post(f"/cases/{case['id']}/ask", json={"text": "Buke tana (chest indrawing) ache ki?"})
    assert r.status_code == 200 and r.json()["status"] == "amber_pending"
    q = inbox(api, VD, start)[-1]["text"]
    assert "Buke tana" in q and case["code"] in q
    other = sign_in(TestClient(app, base_url="https://testserver"), "01710000092")
    assert case["id"] not in {c["id"] for c in other.get("/cases").json()}  # asking takes the case
    sms(api, VD, f"{case['code'].lower()} na, buke tana nai. khete parche.")
    detail = api.get(f"/cases/{case['id']}").json()
    thread = [(m["direction"], m["text"]) for m in detail["messages"]]
    assert ("in", "na, buke tana nai. khete parche.") in thread and sum("jante chan" in t for _, t in thread) == 1
    assert len(api.get("/cases").json()) == 1  # the answer did not open a new case
    r = api.post(f"/cases/{case['id']}/approve", json={"text": "Amoxicillin syrup 250 mg BD x 5 din. Napa 120 mg jor hole."})
    final = [m["text"] for m in inbox(api, VD, start) if "poramorsho" in m["text"]]
    assert final == [f"Ashwas {case['code']}: Sandbox Doctor 1 er poramorsho: Amoxicillin syrup 250 mg BD x 5 din. Napa 120 mg jor hole."]


def test_a_rewrite_may_not_change_the_doctors_plan():
    from app.rules.checker import check_rewrite

    plan = "Amoxicillin 250 mg BD x 5 din"
    assert check_rewrite(plan, "Amoxicillin 250 mg din e 2 bar, 5 din") == []
    assert check_rewrite(plan, "Amoxicillin 500 mg din e 2 bar, 5 din") == ["number 500 not in the doctor's plan"]
    assert "mentions azithromycin, not in the doctor's plan" in check_rewrite(plan, "Zimax 250 mg 2 bar 5 din")
    assert "drops amoxicillin from the doctor's plan" in check_rewrite(plan, "250 mg 2 bar 5 din")


def test_admin_sees_village_doctors_and_what_each_doctor_is_owed(api):
    from tests.conftest import SANDBOX_ADMIN

    sms(api, VD, "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa")
    case = last_case(api)
    api.post(f"/cases/{case['id']}/approve", json={})
    otp = next(m["text"] for m in inbox(api, VD) if m["text"].startswith("Applink OTP")).split()[2].rstrip(":")
    sms(api, VD, f"PAY {otp}")
    admin = sign_in(TestClient(app, base_url="https://testserver"), SANDBOX_ADMIN)
    me = next(d for d in admin.get("/admin/doctors").json() if d["bmdc"] == "SANDBOX-1")
    assert (me["reviews"], me["paid_reviews"], me["earned_bdt"]) == (1, 1, 7)
    vd = admin.get("/admin/village-doctors").json()[0]
    assert vd["code"] == "VD-001" and vd["subscription"] == "active" and vd["cases"] == {"AMBER": 1}
    assert [t["topic"] for t in vd["learning"]] == ["antibiotic"]
    assert "01710000001" not in str(vd)  # phone numbers are masked
    assert api.get("/admin/village-doctors").status_code == 403  # doctors cannot see it


def test_village_doctor_learning_counts_only_plan_mistakes(api, fresh_db):
    from app.db.models import VillageDoctor
    from app.db.session import session
    from app.review.learning import record

    sms(api, VD, "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa")
    api.post(f"/cases/{last_case(api)['id']}/approve", json={})
    assert any("shikkha: Shishur druto shash" in m["text"] for m in inbox(api, VD))
    sms(api, VD, "mohila 25 bochor pregnant jor 2 din dibo napa 500")  # AMBER because of the patient, not a mistake
    sms(api, VD, "chele 2 bochor 12kg jor 2 din khashi nishshash 46 dibo amoxicillin syp 300mg 2 bar 5 din")
    assert any("GREEN. Plan thik ache. amoxicillin" in m["text"] for m in inbox(api, VD))
    with session() as s:
        vd = s.query(VillageDoctor).filter_by(code="VD-001").one()
        rows = {r["topic"]: r for r in record(s, vd.id)}
    assert set(rows) == {"antibiotic"}  # the pregnancy case is not counted
    assert rows["antibiotic"] == {"topic": "antibiotic", "title": "Antibiotic choice", "mistakes": 1,
                                  "right_since_last": 1, "repeated_after_lesson": 0}
