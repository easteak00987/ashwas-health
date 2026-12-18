"""Live Applink OTP: one valid OTP per number at a time, and failures keep a scrubbed explanation."""
from app import config



def test_valid_applink_otp_is_not_requested_twice(fresh_db, monkeypatch):
    from app import auth
    from app.applink.client import LiveApplink
    from app.db.session import session

    phone = "01710000049"
    monkeypatch.setattr(config, "APPLINK_TESTING", True)
    monkeypatch.setattr(config, "APPLINK_TEST_NUMBERS", {phone})
    monkeypatch.setattr(config, "APPLINK_FREE_REGISTRATION_CONFIRMED", True)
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
