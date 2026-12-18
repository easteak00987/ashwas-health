"""The patient's own web page gives the same records as their SMS replies, and only their own."""
from sqlalchemy import func, select

from app.db.models import Checkin
from app.db.session import session
from tests.conftest import sign_in
from tests.test_security import VD, c, enrol as start, family_client, sms  # noqa: F401, F811  (c is a fixture)

PATIENT, FAMILY, OTHER = "01710000002", "01710000003", "01710000012"


def enrol(c, patient, family):
    pid = start(c, patient, family)
    sms(c, VD, "DISP OK")  # reminders start once the village doctor confirms what was given
    return pid


def taken_count(pid):
    with session() as s:
        return s.scalar(select(func.count()).select_from(Checkin).where(Checkin.patient_id == pid, Checkin.category == "taken"))


def sent_dose(api, pid):
    week = api.get(f"/kemon/patients/{pid}").json()["week"]
    return next(d for day in week for d in day["doses"] if d["status"] in ("sent", "missed"))


def test_patient_signs_in_and_sees_only_their_own_record(c):
    sign_in(c)
    mine, other = enrol(c, PATIENT, FAMILY), enrol(c, OTHER, "01710000013")
    me = family_client(PATIENT)
    assert me.get("/auth/me").json()["role"] == "patient"
    assert [p["id"] for p in me.get("/kemon/patients").json()] == [mine]
    assert me.get(f"/kemon/patients/{other}").status_code == 404
    assert me.get("/cases").status_code == 403
    assert family_client(FAMILY).post("/patient/checkin", json={"answer": "fine"}).status_code == 403


def test_mark_taken_on_the_web_counts_once_across_channels(c):
    sign_in(c)
    pid = enrol(c, PATIENT, FAMILY)
    c.post("/demo/advance", json={"hours": 24})
    me = family_client(PATIENT)
    dose = sent_dose(me, pid)
    r = me.post("/patient/checkin", json={"answer": "taken", "schedule_id": dose["id"]}).json()
    assert "kheyechen" in r["reply"]
    again = me.post("/patient/checkin", json={"answer": "taken", "schedule_id": dose["id"]}).json()
    assert "age-i" in again["reply"] and taken_count(pid) == 1
    assert me.post("/patient/checkin", json={"answer": "taken", "schedule_id": 999999}).status_code == 404


def test_unwell_on_the_web_can_be_answered_by_sms(c):
    sign_in(c)
    pid = enrol(c, PATIENT, FAMILY)
    c.post("/demo/advance", json={"hours": 24})
    me = family_client(PATIENT)
    r = me.post("/patient/checkin", json={"answer": "unwell"}).json()
    assert r["question"] == "unwell"
    assert me.get("/patient/menu/unwell").json()["options"][0] == "matha ghora"
    sms(c, PATIENT, "1")  # the follow-up answered from the phone instead
    son = [m["text"] for m in c.get("/demo/outbox", params={"phone": FAMILY}).json()]
    assert any("matha ghora" in t for t in son)
    assert c.get(f"/kemon/patients/{pid}").json()["checkins"][0]["category"] == "dizziness"


def test_web_reading_runs_the_same_rules(c):
    sign_in(c)
    pid = enrol(c, PATIENT, FAMILY)
    me = family_client(PATIENT)
    assert me.post("/patient/reading", json={"kind": "bp", "value1": 90, "value2": 140}).status_code == 400
    assert me.post("/patient/reading", json={"kind": "sugar", "value1": 140}).status_code == 400
    r = me.post("/patient/reading", json={"kind": "bp", "value1": 190, "value2": 125}).json()
    assert "999" in r["reply"]
    assert c.get(f"/kemon/patients/{pid}").json()["readings"][0]["verdict"] == "RED"


def test_stopped_patient_keeps_their_history_but_cannot_check_in(c):
    sign_in(c)
    pid = enrol(c, PATIENT, FAMILY)
    me = family_client(PATIENT)
    assert me.post(f"/kemon/patients/{pid}/stop").status_code == 200
    assert me.post("/patient/checkin", json={"answer": "fine"}).status_code == 409
    assert me.get(f"/kemon/patients/{pid}").status_code == 200
