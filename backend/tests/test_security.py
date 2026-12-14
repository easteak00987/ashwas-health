"""Final audit, section A: who can reach what, field tampering, sessions, OTP abuse, webhooks, production surface."""
import logging
import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import auth, config
from app.db.models import LoginCode, User
from app.db.session import session
from app.main import app, create_app
from tests.conftest import SANDBOX_ADMIN, SANDBOX_DOCTOR, sign_in

VD = "01710000001"
# Exact paths that work without a session. A new route is private unless it is added here on purpose.
PUBLIC = {"/status", "/r/{token}", "/auth/code", "/auth/signup", "/auth/village-signup", "/auth/verify", "/auth/logout",
          "/applink/sms/receive", "/applink/ussd/receive", "/applink/subscription/notify",
          "/applink/caas/charging-notification", "/applink/notify"}


@pytest.fixture
def c(fresh_db):
    with TestClient(app, base_url="https://testserver") as client:
        yield client


def new_client():
    return TestClient(app, base_url="https://testserver")


def sms(c, phone, text):
    c.post("/applink/sms/receive", json={"from": phone, "text": text})


def test_every_route_needs_a_session_unless_listed(c):
    seen = set()
    for path, ops in app.openapi()["paths"].items():  # every API route (docs pages exist only in the sandbox)
        if path in PUBLIC or path.startswith("/demo/"):
            continue
        seen.add(path)
        for method in ops:
            r = c.request(method.upper(), re.sub(r"\{[^}]+\}", "1", path), json={})
            assert r.status_code in (401, 403), f"{method} {path} -> {r.status_code}: add a role check or list it as public"
    assert "/cases" in seen and "/admin/doctors" in seen


def test_production_has_no_docs_demo_or_mock_routes(monkeypatch):
    monkeypatch.setattr(config, "SANDBOX", False)
    prod = create_app()
    assert prod.docs_url is None and prod.openapi_url is None and prod.redoc_url is None
    assert not any(p.startswith("/demo") for p in prod.openapi()["paths"])
    client = TestClient(prod)  # no `with`: the startup checks rightly refuse production in mock mode
    assert client.get("/docs").status_code == 404 and client.get("/openapi.json").status_code == 404


def test_errors_never_send_a_stack_trace(monkeypatch):
    broken = create_app()

    @broken.get("/boom")
    def boom():
        raise RuntimeError("secret internals 01712345678")

    with TestClient(broken, raise_server_exceptions=False) as client:
        r = client.get("/boom")
    assert r.status_code == 500 and "secret" not in r.text and "Traceback" not in r.text


# ---------------------------------------------------------------- record-level access

def enrol(c, patient, family, vd=VD):
    sms(c, vd, "mohila 68 matha ghora matha betha BP 170/100 dibo amlodipine 5mg")
    case = c.get("/cases").json()[0]
    c.post(f"/cases/{case['id']}/approve", json={})
    sms(c, vd, f"KA {patient} {family} Rahima")
    otp = next(m["text"] for m in c.get("/demo/outbox", params={"phone": patient}).json() if "OTP" in m["text"])
    sms(c, patient, re.search(r"\d{4,6}", otp).group())
    return max(p["id"] for p in c.get("/kemon/patients").json())


def family_client(phone):
    f = new_client().__enter__()
    code = f.post("/auth/code", json={"phone": phone}).json()["sandbox_code"]
    f.post("/auth/verify", json={"phone": phone, "code": code})
    return f


def test_family_a_cannot_reach_family_b_patient(c):
    sign_in(c)
    a = enrol(c, "01710000002", "01710000003")
    b = enrol(c, "01710000012", "01710000013")
    fam_a = family_client("01710000003")
    assert [p["id"] for p in fam_a.get("/kemon/patients").json()] == [a]
    assert fam_a.get(f"/kemon/patients/{b}").status_code == 404
    assert fam_a.post("/kemon/summary", json={"patient_id": b}).status_code == 404
    assert fam_a.post("/kemon/summary", json={"patient_phone": "01710000012"}).status_code == 404


def test_pending_or_rejected_doctor_cannot_see_the_queue(c):
    r = c.post("/auth/signup", json={"name": "Dr Pending", "phone": "01812345670", "bmdc": "A-55555"}).json()
    c.post("/auth/verify", json={"phone": "01812345670", "code": r["sandbox_code"]})
    assert c.get("/cases").status_code == 403
    with new_client() as admin:
        sign_in(admin, SANDBOX_ADMIN)
        doc = next(d for d in admin.get("/admin/doctors").json() if d["name"] == "Dr Pending")
        admin.post(f"/admin/doctors/{doc['id']}", json={"approve": False})
    assert c.get("/cases").status_code == 403  # the session they already had stops working too
    assert c.post("/auth/code", json={"phone": "01812345670"}).json() == {"sent": True}  # and no new code is sent
    assert not any("sign-in code" in m["text"] for m in c.get("/demo/outbox", params={"phone": "01812345670"}).json()[1:])


def test_a_case_cannot_be_approved_twice_or_after_escalation(c):
    sign_in(c)
    sms(c, VD, "purush 35 jor 2 din dibo napa 500 + ace 500")
    sms(c, VD, "mohila 68 matha ghora matha betha BP 170/100 dibo amlodipine 5mg")
    first, second = [x["id"] for x in c.get("/cases", params={"status": "amber_pending"}).json()][:2]
    assert c.post(f"/cases/{first}/approve", json={}).status_code == 200
    assert c.post(f"/cases/{second}/escalate").status_code == 200
    with new_client() as other:
        sign_in(other, "01710000092")
        for case_id in (first, second):
            assert other.post(f"/cases/{case_id}/approve", json={"text": "changed"}).status_code == 409
            assert other.post(f"/cases/{case_id}/escalate").status_code == 409


def test_non_admins_cannot_reach_any_admin_api(c):
    sign_in(c)
    admin_paths = [(p, ops) for p, ops in app.openapi()["paths"].items() if p.startswith("/admin")]
    assert admin_paths
    fam = None
    for who in ("doctor", "family"):
        if who == "family":
            fam = family_client(enrol_family(c))
        client = c if who == "doctor" else fam
        for path, ops in admin_paths:
            for method in ops:
                got = client.request(method.upper(), re.sub(r"\{[^}]+\}", "1", path), json={"approve": True})
                assert got.status_code == 403, f"{who} {method} {path} -> {got.status_code}"


def enrol_family(c):
    enrol(c, "01710000022", "01710000023")
    return "01710000023"


# ---------------------------------------------------------------- field tampering

def test_signup_cannot_set_role_status_or_verification(c):
    body = {"name": "Mallory", "phone": "01812340000", "bmdc": "A-11111", "role": "admin", "status": "approved",
            "approved": True, "bmdc_verified": True, "user_id": 1, "id": 1, "is_sandbox": False}
    code = c.post("/auth/signup", json=body).json()["sandbox_code"]
    me = c.post("/auth/verify", json={"phone": "01812340000", "code": code, "role": "admin"}).json()
    assert me["role"] == "doctor" and me["status"] == "pending"
    assert c.get("/admin/doctors").status_code == 403


def test_approve_body_cannot_set_verdict_status_or_price(c):
    sign_in(c)
    sms(c, VD, "purush 35 jor 2 din dibo napa 500 + ace 500")
    case = c.get("/cases").json()[0]
    r = c.post(f"/cases/{case['id']}/approve", json={"verdict": "GREEN", "status": "red", "amount": "0.00",
                                                       "doctor_id": 2, "approved": True}).json()
    assert r["verdict"] == "AMBER" and r["status"] == "approved"
    assert r["review"][0]["bmdc"] != "" and r["review"][0]["doctor"]  # the signed-in doctor, not doctor_id 2
    from app.db.models import Charge
    with session() as s:
        assert s.scalar(select(Charge.amount).where(Charge.case_id == case["id"])) == "10.00"


# ---------------------------------------------------------------- responses

def test_lists_show_masked_phones_and_no_audit_internals(c):
    sign_in(c)
    pid = enrol(c, "01710000002", "01710000003")
    row = c.get("/kemon/patients").json()[0]
    assert row["phone"] == "017••••0002" and row["family"] == ["017••••0003"]
    detail = c.get(f"/kemon/patients/{pid}").json()
    assert "01710000002" not in str(detail) and "01710000003" not in str(detail)
    assert all("detail" not in a for a in c.get("/audit").json())
    with new_client() as admin:
        sign_in(admin, SANDBOX_ADMIN)
        assert all("••••" in d["phone"] for d in admin.get("/admin/doctors").json())


def test_inputs_are_validated(c):
    assert c.post("/auth/code", json={"phone": "12345"}).status_code == 400
    assert c.post("/auth/verify", json={"phone": SANDBOX_DOCTOR, "code": "12ab56"}).status_code == 422
    assert c.post("/auth/signup", json={"name": "Dr X", "phone": "01812345671", "bmdc": "<script>"}).status_code == 400
    assert c.post("/auth/signup", json={"name": "x" * 81, "phone": "01812345671", "bmdc": "A-1"}).status_code == 422
    assert c.post("/applink/sms/receive", content=b"x" * 70_000, headers={"content-type": "application/json"}).status_code == 413


# ---------------------------------------------------------------- sessions

def test_sign_in_issues_a_new_session_and_ends_the_old_one(c):
    sign_in(c)
    old = c.cookies.get(auth.COOKIE)
    code = c.post("/auth/code", json={"phone": SANDBOX_DOCTOR}).json()["sandbox_code"]
    r = c.post("/auth/verify", json={"phone": SANDBOX_DOCTOR, "code": code})
    new = r.cookies.get(auth.COOKIE)
    assert new and new != old
    with new_client() as stale:
        stale.cookies.set(auth.COOKIE, old)
        assert stale.get("/auth/me").status_code == 401


# ---------------------------------------------------------------- OTP abuse

def test_global_code_limit_stops_sms_pumping_and_logs_an_alert(c, monkeypatch, caplog):
    monkeypatch.setattr(config, "OTP_GLOBAL_PER_HOUR", 3)
    with session() as s:
        for i in range(3):
            s.add(LoginCode(phone=f"0171000010{i}", code_hash="x", expires_at=auth.datetime.now()))
        s.commit()
    with caplog.at_level(logging.ERROR, logger="ashwas.auth"):
        assert c.post("/auth/code", json={"phone": SANDBOX_DOCTOR}).status_code == 429
    assert any(getattr(r, "alert", "") == "otp_global_limit" for r in caplog.records)


def test_code_expires_after_five_minutes(c):
    code = c.post("/auth/code", json={"phone": SANDBOX_DOCTOR}).json()["sandbox_code"]
    with session() as s:
        row = s.scalar(select(LoginCode).order_by(LoginCode.id.desc()))
        assert abs((row.expires_at - row.created_at).total_seconds() - 300) < 5
        row.expires_at = auth.datetime.now() - auth.timedelta(seconds=1)
        s.commit()
    assert c.post("/auth/verify", json={"phone": SANDBOX_DOCTOR, "code": code}).status_code == 400


def test_turnstile_is_checked_only_when_configured(c, monkeypatch):
    calls = []

    class Reply:
        def __init__(self, ok):
            self.ok = ok

        def json(self):
            return {"success": self.ok}

    monkeypatch.setattr(auth.httpx, "post", lambda url, **kw: calls.append(kw["data"]) or Reply(kw["data"]["response"] == "good"))
    assert c.post("/auth/code", json={"phone": SANDBOX_DOCTOR}).status_code == 200 and not calls  # off by default
    monkeypatch.setattr(config, "TURNSTILE_SECRET_KEY", "secret")
    assert c.post("/auth/code", json={"phone": SANDBOX_DOCTOR}).status_code == 400
    assert c.post("/auth/code", json={"phone": SANDBOX_DOCTOR, "turnstile": "good"}).status_code == 200
    assert c.post("/auth/signup", json={"name": "Dr T", "phone": "01812345672", "bmdc": "A-2"}).status_code == 400


# ---------------------------------------------------------------- webhooks

def test_refused_webhook_is_logged_without_its_body(c, monkeypatch, caplog):
    monkeypatch.setattr(config, "APPLINK_MODE", "live")
    monkeypatch.setattr(config, "APPLINK_APP_ID", "APP_000123")
    monkeypatch.setattr(config, "APPLINK_API_KEY", "real-key")
    with caplog.at_level(logging.WARNING, logger="ashwas.api"):
        r = c.post("/applink/sms/receive", json={"applicationId": "APP_000999", "sourceAddress": "tel:8801710000001",
                                                 "message": "chele khichuni secret-body", "password": "guess"})
    assert r.status_code == 401
    logged = " ".join(f"{rec.getMessage()} {vars(rec)}" for rec in caplog.records)
    assert "applink webhook refused" in logged and "secret-body" not in logged and "guess" not in logged


def test_admin_decisions_are_audited_with_who(c):
    c.post("/auth/signup", json={"name": "Dr Audit", "phone": "01812345673", "bmdc": "A-77777"})
    with new_client() as admin:
        sign_in(admin, SANDBOX_ADMIN)
        doc = next(d for d in admin.get("/admin/doctors").json() if d["name"] == "Dr Audit")
        admin.post(f"/admin/doctors/{doc['id']}", json={"approve": False})
        row = next(a for a in admin.get("/audit").json() if "Dr Audit" in a["summary"])
    with session() as s:
        admin_name = s.scalar(select(User.name).where(User.phone == SANDBOX_ADMIN))
    assert "rejected" in row["summary"] and row["actor"] == admin_name and row["at"]


def test_sentry_events_carry_no_personal_data():
    from app.logs import scrub_event

    event = {"message": "failed for 01712345678", "user": {"ip_address": "1.2.3.4"},
             "request": {"url": "https://x/applink/sms/receive", "data": "chele khichuni", "cookies": "ashwas_session=abc",
                         "headers": {"cookie": "x"}, "query_string": "phone=01712345678"},
             "exception": {"values": [{"value": "bad phone 01712345678 code: 123456",
                                       "stacktrace": {"frames": [{"vars": {"text": "chele khichuni"}}]}}]},
             "breadcrumbs": {"values": [{"message": "sms to 01712345678", "data": {"body": "x"}}]}}
    out = str(scrub_event(event))
    assert "01712345678" not in out and "khichuni" not in out and "ashwas_session" not in out and "123456" not in out
    assert "1.2.3.4" not in out and "applink/sms/receive" in out


def test_sentry_is_off_without_a_dsn(monkeypatch):
    import sys

    monkeypatch.setattr(config, "SENTRY_DSN", "")
    sys.modules.pop("sentry_sdk", None)
    create_app()
    assert "sentry_sdk" not in sys.modules
