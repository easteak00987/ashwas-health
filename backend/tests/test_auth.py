"""Accounts, sessions, permissions, webhook checks and what the AI provider may see."""
import re
import uuid

import pytest
from fastapi.testclient import TestClient

from app.applink.client import to_tel
from app.main import app
from tests.conftest import SANDBOX_ADMIN, SANDBOX_DOCTOR, sign_in

VD, PATIENT, FAMILY = "01710000001", "01710000002", "01710000003"
PUBLIC = {"/status", "/r/{token}"}


@pytest.fixture
def anon(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        yield c


def test_every_private_route_refuses_without_a_session(anon):
    for path, ops in app.openapi()["paths"].items():
        if path in PUBLIC or path.startswith(("/applink/", "/auth/", "/demo/")):
            continue
        url = re.sub(r"\{[^}]+\}", "1", path)
        for method in ops:
            r = anon.request(method.upper(), url, json={})
            assert r.status_code in (401, 403), f"{method} {path} -> {r.status_code}"


def test_code_sign_in_sets_a_secure_httponly_cookie(anon):
    code = anon.post("/auth/code", json={"phone": SANDBOX_DOCTOR}).json()["sandbox_code"]
    assert anon.post("/auth/verify", json={"phone": SANDBOX_DOCTOR, "code": "000000" if code != "000000" else "111111"}).status_code == 400
    r = anon.post("/auth/verify", json={"phone": SANDBOX_DOCTOR, "code": code})
    cookie = r.headers["set-cookie"].lower()
    assert r.status_code == 200 and "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    assert anon.get("/cases").status_code == 200
    assert anon.post("/auth/verify", json={"phone": SANDBOX_DOCTOR, "code": code}).status_code == 400  # one use
    anon.post("/auth/logout")
    assert anon.get("/cases").status_code == 401


def test_unknown_numbers_get_the_same_answer_and_no_sms(anon):
    r = anon.post("/auth/code", json={"phone": "01899999999"}).json()
    assert r == {"sent": True}
    assert not anon.get("/demo/outbox", params={"phone": "01899999999"}).json()


def test_codes_are_limited_per_number(anon):
    for _ in range(5):
        anon.post("/auth/code", json={"phone": SANDBOX_DOCTOR})
    assert anon.post("/auth/code", json={"phone": SANDBOX_DOCTOR}).status_code == 429


def test_code_tries_are_limited(anon):
    code = anon.post("/auth/code", json={"phone": SANDBOX_DOCTOR}).json()["sandbox_code"]
    wrong = "123456" if code != "123456" else "654321"
    for _ in range(5):
        anon.post("/auth/verify", json={"phone": SANDBOX_DOCTOR, "code": wrong})
    assert anon.post("/auth/verify", json={"phone": SANDBOX_DOCTOR, "code": code}).status_code == 400


def test_new_doctor_waits_for_admin_approval(anon):
    r = anon.post("/auth/signup", json={"name": "New Doctor", "phone": "01812345678", "bmdc": "A-12345"}).json()
    anon.post("/auth/verify", json={"phone": "01812345678", "code": r["sandbox_code"]})
    assert anon.get("/auth/me").json()["status"] == "pending"
    assert anon.get("/cases").status_code == 403
    with TestClient(app, base_url="https://testserver") as admin:
        sign_in(admin, SANDBOX_ADMIN)
        doc = next(d for d in admin.get("/admin/doctors").json() if d["phone"] == "01812345678")
        assert admin.post(f"/admin/doctors/{doc['id']}", json={"approve": True}).json()["status"] == "approved"
    assert anon.get("/cases").status_code == 200
    assert anon.get("/admin/doctors").status_code == 403


def sms(c, phone, text):
    c.post("/applink/sms/receive", json={"from": phone, "text": text})


def enrol(c):
    """Scenario 5 up to consent: an approved AMBER case and Kemon Achen for Rahima, son Karim."""
    sign_in(c)
    sms(c, VD, "mohila 68 matha ghora matha betha BP 170/100 dibo amlodipine 5mg")
    case = c.get("/cases").json()[0]
    c.post(f"/cases/{case['id']}/approve", json={})
    sms(c, VD, f"KA {PATIENT} {FAMILY} Rahima")
    otp = next(m["text"] for m in c.get("/demo/outbox", params={"phone": PATIENT}).json() if "OTP" in m["text"])
    sms(c, PATIENT, re.search(r"\d{4,6}", otp).group())


def test_family_sees_only_their_own_patient(anon):
    enrol(anon)
    pid = anon.get("/kemon/patients").json()[0]["id"]
    with TestClient(app, base_url="https://testserver") as fam:
        code = fam.post("/auth/code", json={"phone": FAMILY}).json()["sandbox_code"]
        assert fam.post("/auth/verify", json={"phone": FAMILY, "code": code}).json()["role"] == "family"
        assert [p["id"] for p in fam.get("/kemon/patients").json()] == [pid]
        assert fam.get(f"/kemon/patients/{pid}").status_code == 200
        assert fam.get(f"/kemon/patients/{pid + 1}").status_code == 404
        for path in ("/cases", "/audit", "/signals"):
            assert fam.get(path).status_code == 403
    with TestClient(app, base_url="https://testserver") as other:
        sign_in(other, "01710000092")  # a doctor who did not review this case
        assert other.get("/kemon/patients").json() == []
        assert other.get(f"/kemon/patients/{pid}").status_code == 404


def test_admin_can_view_but_not_approve(anon):
    sign_in(anon, SANDBOX_ADMIN)
    sms(anon, VD, "purush 35 jor 2 din dibo napa 500 + ace 500")
    case = anon.get("/cases").json()[0]
    assert anon.post(f"/cases/{case['id']}/approve", json={}).status_code == 403


@pytest.fixture
def live(monkeypatch):
    from app import config

    monkeypatch.setattr(config, "APPLINK_MODE", "live")
    monkeypatch.setattr(config, "APPLINK_APP_ID", "APP_000123")
    monkeypatch.setattr(config, "APPLINK_API_KEY", "real-key")
    return config


def mo(app_id="APP_000123"):
    return {"version": "1.0", "applicationId": app_id, "sourceAddress": to_tel(VD), "message": "hi",
            "requestId": uuid.uuid4().hex, "encoding": "0"}


def test_live_webhooks_check_app_id_password_and_ip(anon, live, monkeypatch):
    assert anon.post("/applink/sms/receive", json=mo("APP_999999")).status_code == 401
    assert anon.post("/applink/subscription/notify", json={"applicationId": "APP_000123", "password": "wrong",
                                                           "subscriberId": to_tel(VD), "status": "REGISTERED"}).status_code == 401
    monkeypatch.setattr(live, "APPLINK_ALLOWED_IPS", {"203.0.113.9"})
    assert anon.post("/applink/sms/receive", json=mo()).status_code == 401
    assert anon.post("/applink/caas/charging-notification", json={"externalTrxId": "x"}).status_code == 401


def test_mock_webhooks_are_closed_outside_the_sandbox(anon, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "SANDBOX", False)
    assert anon.post("/applink/sms/receive", json={"from": VD, "text": "hi"}).status_code == 401


def test_the_ai_provider_never_sees_phone_numbers_or_names(monkeypatch):
    from app.ai import llm, writer
    from app.ai.llm import redact

    assert redact("baba 01712345678, +880 1712-345678 ba 8801712345678") == "baba [phone], [phone] ba [phone]"
    seen = []
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "provider", lambda: "anthropic")

    def fake_text(system, user, max_tokens=600):
        seen.append(redact(user))  # what complete_text would send
        return "NAME bhalo achen.", llm.Meta("x", "x", 1, True)

    monkeypatch.setattr(llm, "complete_text", fake_text)
    text, _ = writer.weekly_summary("Rahima", 5, 6, [], [], ["amlodipine"])
    assert "Rahima" not in seen[-1] and text.startswith("Rahima")


def test_referral_link_expires(anon):
    from datetime import datetime, timedelta

    from app.db.models import Case
    from app.db.session import session

    sms(anon, VD, "chele 2 bochor khichuni, kichu khete parche na")
    with session() as s:
        c = s.query(Case).filter(Case.ref_token.is_not(None)).one()
        token = c.ref_token
        c.ref_expires_at = datetime.now() - timedelta(minutes=1)
        s.commit()
    assert anon.get(f"/r/{token}").status_code == 404


def test_create_admin_cli(fresh_db):
    from sqlalchemy import select

    from app.admin import main
    from app.db.models import User
    from app.db.session import session

    main(["create-admin", "--phone", "+8801812340000", "--name", "First Admin"])
    with session() as s:
        u = s.scalar(select(User).where(User.phone == "01812340000"))
        assert u.role == "admin" and u.status == "approved"
