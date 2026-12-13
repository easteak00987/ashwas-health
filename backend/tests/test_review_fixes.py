"""Fixes from the code review (2026-12-13): checker dose numbers, antibiotic indication, new vital rules,
and Kemon Achen refusing a plan the doctor rewrote."""
from fastapi.testclient import TestClient

from tests.conftest import sign_in
import pytest

from app.main import app
from app.rules import engine
from app.rules.checker import check_reply
from tests.test_rules import case, ids
from tests.test_flow import VD, sms, inbox, last_case


def test_checker_blocks_case_number_used_as_dose():
    # Weight 12 kg is a case number, but "12 ml" is a dose: it must come from the plan, not the case.
    x = case(age=3, weight=12, symptoms=["fever"], temp_f=101, drugs=[("napa", "6 ml 3 bar")])
    r = engine.evaluate_case(x)
    assert any("dose 12 ml" in p for p in check_reply("Napa 12 ml 3 bar", r, x))
    assert not any(p.startswith("dose") for p in check_reply("Shishu 12 kg, jor 101", r, x))


def test_fast_breathing_symptom_without_fast_rate_is_not_an_indication():
    # A 3-year-old breathing 30/min is not fast breathing, even if the text says "fast breathing".
    x = case(age=3, weight=14, symptoms=["cough", "fast_breathing"], resp_rate=30, drugs=[("moxacil", "5 ml 2 bar")])
    assert "AMBER_ANTIBIOTIC_NO_INDICATION" in ids(x)


@pytest.mark.parametrize("vitals,rule,verdict", [
    ({"glucose_mmol": 3.2}, "RED_LOW_SUGAR", "RED"),
    ({"bp_sys": 190, "bp_dia": 110}, "AMBER_SEVERE_HIGH_BP", "AMBER"),
    ({"glucose_mmol": 20}, "AMBER_HIGH_SUGAR", "AMBER"),
    ({"temp_f": 104.5}, "AMBER_HIGH_FEVER", "AMBER"),
])
def test_new_vital_rules(vitals, rule, verdict):
    x = case(age=45, symptoms=["fever"], **vitals)
    r = engine.evaluate_case(x)
    assert rule in {h.id for h in r.hits} and r.verdict == verdict


@pytest.fixture
def api(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        yield sign_in(c)


def test_kemon_achen_refused_after_doctor_edit(api):
    sms(api, VD, "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa")
    first = inbox(api, VD)
    c = last_case(api)
    r = api.post(f"/cases/{c['id']}/approve", json={"text": "Moxacil 5 ml 3 bar 5 din dao."})
    assert r.status_code == 200
    after = inbox(api, VD, first[-1]["id"])
    assert not any(m["text"].startswith("Kemon Achen chalu") for m in after)
    sms(api, VD, "KA 01710000002 01710000004 Rina")
    last = inbox(api, VD)[-1]["text"]
    assert "doctor plan bodlechen" in last


def test_patient_sms_reading_is_recorded_not_alerted(api):
    # Enrol Rahima through scenario 5's first steps using the scenario player endpoints is long; use the
    # service directly on a seeded, enrolled patient instead.
    from app.db.session import SessionLocal
    from app.db.models import Patient, Vital, Alert
    from app.kemon_achen import service as ka
    from sqlalchemy import select
    with SessionLocal() as s:
        p = Patient(phone="01710000009", name="Test", enrolled=True)
        s.add(p); s.flush()
        reply = ka.answer(s, p, "165/100", "sms-test")
        assert reply.startswith("BP 165/100")
        assert s.scalar(select(Vital).where(Vital.patient_id == p.id)).kind == "bp"
        assert not s.scalars(select(Alert).where(Alert.patient_id == p.id, Alert.level == "AMBER")).all()
        assert ka.answer(s, p, "sugar 3.2", "sms-test").startswith("Sugar 3.2: bipod")
        s.rollback()
