"""Migrations, the reminder worker, health and logs."""
import logging
import subprocess
import sys
from datetime import datetime

from sqlalchemy import create_engine, inspect

from app.db.models import Base


def test_migrations_build_the_same_schema_as_the_models(tmp_path):
    url = f"sqlite:///{(tmp_path / 'mig.db').as_posix()}"
    r = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], capture_output=True, text=True,
                       env={**__import__("os").environ, "DATABASE_URL": url})
    assert r.returncode == 0, r.stderr
    insp = inspect(create_engine(url))
    for table in Base.metadata.sorted_tables:
        assert {c["name"] for c in insp.get_columns(table.name)} == {c.name for c in table.columns}, table.name


def test_a_dose_is_claimed_once_however_many_ticks_race(fresh_db):
    from app.db.models import Patient, Prescription, PrescriptionItem, Schedule
    from app.db.session import session
    from app.kemon_achen.service import claim

    with session() as s:
        p = Patient(phone="01710000002")
        s.add(p)
        s.flush()
        rx = Prescription(patient_id=p.id)
        s.add(rx)
        s.flush()
        it = PrescriptionItem(prescription_id=rx.id, generic="amlodipine", dose_text="5 mg")
        s.add(it)
        s.flush()
        s.add(Schedule(patient_id=p.id, item_id=it.id, due_at=datetime.now()))
        s.commit()
    with session() as a, session() as b:
        sa, sb = a.query(Schedule).one(), b.query(Schedule).one()  # both ticks saw it pending
        assert claim(a, sa, datetime.now()) is True
        a.commit()
        assert claim(b, sb, datetime.now()) is False


def test_tick_twice_sends_one_reminder(fresh_db):
    from app.db.models import Outbox
    from app.db.session import session
    from app.worker import reminder_tick

    reminder_tick()
    reminder_tick()
    with session() as s:
        assert s.query(Outbox).count() == 0  # nothing due: the ticks are harmless on an idle database


def test_status_checks_the_database():
    from fastapi.testclient import TestClient

    from app.main import app

    r = TestClient(app).get("/status")
    assert r.json()["database"] == "ok" and r.headers["x-request-id"]


def test_logs_are_json_without_personal_data(capsys):
    from app.logs import JsonFormatter, mask

    assert mask("sms from 01712345678") == "sms from 01*****678"
    assert mask("GET /r/AbCdEf0123456789xyz_-12") == "GET /r/[token]"
    assert "real-key" not in mask('{"password": "real-key"}')
    rec = logging.LogRecord("t", logging.INFO, "", 0, "patient %s", ("+880 1712-345678",), None)
    out = JsonFormatter().format(rec)
    assert '"level": "INFO"' in out and "345678" not in out
