"""Live Applink OTP: one valid OTP per number at a time, and failures keep a scrubbed explanation."""
from app import config



def test_valid_applink_otp_is_not_requested_twice(fresh_db, monkeypatch):
    from app import auth
    from app.applink.client import LiveApplink
    from app.db.session import session

    phone = "01710000049"
    monkeypatch.setattr(config, "APPLINK_TESTING", True)
    monkeypatch.setattr(config, "APPLINK_TEST_NUMBERS", {phone})
    monkeypatch.setattr(config, "APPLINK_FREE_REGISTRATION_CONFIRMED", True, raising=False)
    monkeypatch.setattr(auth, "needs_registration", lambda *_: True)
    monkeypatch.setattr(auth, "client", LiveApplink)
    calls = []
    monkeypatch.setattr(LiveApplink, "_post", lambda self, path, body: calls.append(path) or {"statusCode": "S1000", "referenceNo": "R1"})
    with session() as s:
        auth.send_code(s, phone, new_village_doctor=True)
        auth.send_code(s, phone, new_village_doctor=True)
    assert calls == ["/otp/request"]


def test_failed_applink_call_keeps_scrubbed_detail(fresh_db, monkeypatch):
    import httpx
    from app.applink.client import LiveApplink
    from app.db.models import AuditLog
    from app.db.session import session
    from sqlalchemy import select

    monkeypatch.setattr(config, "APPLINK_TESTING", False)
    monkeypatch.setattr(config, "APPLINK_PROXY_URL", "")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(200, json={"statusCode": "E8405", "statusDetail": "Pending request for tel:8801710000049 ref 123456789"}))
    with session() as s:
        LiveApplink(s).request_otp("01710000049")
        detail = s.scalars(select(AuditLog)).all()[-1].detail["detail"]
    assert "Pending request" in detail and "8801710000049" not in detail and "123456789" not in detail


def test_testing_callbacks_open_without_ip_list_but_only_for_whitelisted_senders(monkeypatch):
    import pytest
    from fastapi import HTTPException
    from app.applink.client import allowed_test_number

    monkeypatch.setattr(config, "APPLINK_MODE", "live")
    monkeypatch.setattr(config, "APPLINK_TESTING", True)
    monkeypatch.setattr(config, "APPLINK_OUTBOUND_ONLY", False)
    monkeypatch.setattr(config, "APPLINK_ALLOWED_IPS", set())
    monkeypatch.setattr(config, "APPLINK_APP_ID", "APP_TEST")
    monkeypatch.setattr(config, "APPLINK_API_KEY", "k" * 32)
    monkeypatch.setattr(config, "APPLINK_TEST_NUMBERS", {"01710000050"})
    assert not any("ALLOWED_IPS" in p for p in config.live_config_problems())
    from starlette.requests import Request
    from app.api import verify_applink
    req = Request({"type": "http", "client": ("203.0.113.9", 1), "headers": [], "path": "/x"})
    verify_applink(req, {"applicationId": "APP_TEST"})  # our app ID from any IP passes
    with pytest.raises(HTTPException):
        verify_applink(req, {"applicationId": "APP_OTHER"})
    assert allowed_test_number("tel:8801710000050") and not allowed_test_number("tel:8801710000099")


def test_refused_new_otp_reopens_the_code_already_sent(fresh_db, monkeypatch):
    from datetime import datetime, timedelta
    from app import auth
    from app.applink.client import LiveApplink
    from app.db.models import LoginCode
    from app.db.session import session
    from sqlalchemy import select

    phone = "01710000051"
    monkeypatch.setattr(config, "APPLINK_TESTING", True)
    monkeypatch.setattr(config, "APPLINK_TEST_NUMBERS", {phone})
    monkeypatch.setattr(config, "APPLINK_FREE_REGISTRATION_CONFIRMED", True, raising=False)
    monkeypatch.setattr(auth, "needs_registration", lambda *_: True)
    monkeypatch.setattr(auth, "client", LiveApplink)
    answers = iter([{"statusCode": "S1000", "referenceNo": "R1"}, {"statusCode": "E8405"}])
    monkeypatch.setattr(LiveApplink, "_post", lambda self, path, body: next(answers))
    with session() as s:
        auth.send_code(s, phone, new_village_doctor=True)
        first = s.scalars(select(LoginCode)).one()
        first.expires_at = datetime.now() - timedelta(minutes=1)  # our 5 minutes are over, Applink's are not
        s.commit()
        assert auth.send_code(s, phone, new_village_doctor=True) is None
        s.refresh(first)
        assert first.expires_at > datetime.now() and s.query(LoginCode).count() == 1
