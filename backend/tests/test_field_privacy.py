import base64
import secrets
from datetime import datetime, timedelta
import pytest
from cryptography.exceptions import InvalidTag
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import dialect
from app.db.protected import Protected, cipher
from app.db.models import AuditLog, Outbox
from app.db.session import session
from app.main import app
from app.worker import reminder_tick
from tests.conftest import sign_in


def test_private_fields(monkeypatch):
    monkeypatch.setenv("ASHWAS_FIELD_KEY", base64.b64encode(secrets.token_bytes(64)).decode())
    cipher.cache_clear()
    try:
        for value, lookup in [("01710000001", True), ({"note":"private test"}, False), (12.5,False)]:
            field = Protected("test",lookup)
            encoded = field.process_bind_param(value,dialect())
            assert str(value) not in encoded
            assert (encoded == field.process_bind_param(value,dialect())) == lookup
            assert field.process_result_value(encoded,dialect()) == value
            with pytest.raises(InvalidTag):
                Protected("wrong",lookup).process_result_value(encoded,dialect())
            with pytest.raises(ValueError):
                field.process_result_value("plaintext",dialect())
    finally:
        cipher.cache_clear()


def test_isolation(fresh_db):
    with TestClient(app,base_url="https://testserver") as a, TestClient(app,base_url="https://testserver") as b:
        sign_in(a)
        sign_in(b,"01710000092")
        sms="mohila 68 matha ghora matha betha BP 170/100 dibo amlodipine 5mg"
        a.post("/applink/sms/receive",json={"from":"01710000001","text":sms}).raise_for_status()
        row=a.get("/cases").json()[0]
        assert a.get("/demo/outbox").json() and not b.get("/demo/outbox").json()
        assert b.get("/demo/decision/"+row["code"]).json() is None
        assert b.post("/demo/approve").status_code==409
        path="/cases/"+str(row["id"])
        a.post(path+"/approve",json={}).raise_for_status()
        assert b.get(path).status_code==404 and not b.get("/cases").json()
        assert a.get(path).is_success
        with session() as db:
            entries=list(db.scalars(select(AuditLog)))
            assert any(r.kind=="access" for r in entries)
            assert all(sms not in r.summary and "01710000001" not in r.summary for r in entries)


def test_old_simulator_output_expires(fresh_db):
    with session() as db:
        db.add(Outbox(to="01710000001",text="old",created_at=datetime.now()-timedelta(days=2)))
        db.commit()
    reminder_tick()
    with session() as db:
        assert not db.scalar(select(Outbox.id))
