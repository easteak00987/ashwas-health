import pytest
from fastapi.testclient import TestClient

from app import config
from app.db.session import verify_database
from app.main import create_app


@pytest.mark.parametrize("sandbox,testing,mode,expected", [
    (True, False, "mock", 200),
    (True, True, "live", 404),
    (True, False, "live", 404),
    (False, False, "live", 404),
])
def test_demo_routes(monkeypatch, sandbox, testing, mode, expected):
    monkeypatch.setattr(config, "SANDBOX", sandbox)
    monkeypatch.setattr(config, "APPLINK_TESTING", testing)
    monkeypatch.setattr(config, "APPLINK_MODE", mode)
    # Route-only check, never start the scheduler or contact a carrier.
    response = TestClient(create_app()).get("/demo/scenarios")
    assert response.status_code == expected


def test_demo_database_rejects_live_traffic(monkeypatch):
    monkeypatch.setattr(config, "SANDBOX", True)
    monkeypatch.setattr(config, "APPLINK_TESTING", False)
    monkeypatch.setattr(config, "APPLINK_MODE", "live")
    with pytest.raises(RuntimeError, match="restricted carrier"):
        verify_database()


def test_cross_mode_posts_never_dispatch(monkeypatch):
    monkeypatch.setattr(config, "APPLINK_MODE", "mock")
    api = TestClient(create_app())
    assert api.post("/auth/code", headers={"X-Ashwas-Mode": "carrier"}).status_code == 409
    monkeypatch.setattr(config, "APPLINK_MODE", "live")
    monkeypatch.setattr(config, "APPLINK_TESTING", True)
    assert api.post("/auth/code", headers={"X-Ashwas-Mode": "demo"}).status_code == 409


def test_charging_hold(monkeypatch):
    from app.applink import client as adapter

    monkeypatch.setattr(config, "APPLINK_TESTING", True)
    monkeypatch.setattr(config, "APPLINK_FREE_REGISTRATION_CONFIRMED", False)
    monkeypatch.setattr(config, "APPLINK_TEST_NUMBERS", {"01710000001"})
    monkeypatch.setattr(config, "APPLINK_PROXY_URL", "")
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        return adapter.httpx.Response(200, json={"statusCode": "S1000"})

    monkeypatch.setattr(adapter.httpx, "post", post)
    from sqlalchemy.orm import Session
    live = adapter.LiveApplink(Session())
    assert not live.subscribe("01710000001")
    assert not live.request_otp("01710000001")
    assert not live.verify_otp("ref", "123456")
    assert not live.caas_start("01710000001", "10", "test")
    assert not calls
    assert live.unsubscribe("01710000001")
    assert len(calls) == 1


def test_placeholder_key_blocks_startup(monkeypatch):
    monkeypatch.setattr(config, "APPLINK_MODE", "live")
    monkeypatch.setattr(config, "APPLINK_API_KEY", "PASTE_NEW_KEY_HERE")
    assert any("APPLINK_API_KEY" in reason for reason in config.live_config_problems())

def test_carrier_signup_requires_daily_fee_ack(monkeypatch):
    monkeypatch.setattr(config, "APPLINK_TESTING", True)
    api = TestClient(create_app())
    response = api.post("/auth/village-signup", json={
        "phone": "01710000001", "name": "Test Doctor", "union": "Test", "upazila": "Test",
    })
    assert response.status_code == 409
    assert "Tk 1" in response.json()["detail"]


def test_callback_ignores_spoofed_forwarded_prefix(monkeypatch):
    from starlette.requests import Request
    from app.auth import client_ip

    monkeypatch.setattr(config, "TRUSTED_PROXIES", {"127.0.0.1", "10.0.0.1"})
    req = Request({"type": "http", "client": ("127.0.0.1", 9000),
                   "headers": [(b"x-forwarded-for", b"192.0.2.10, 198.51.100.5, 10.0.0.1")]})
    assert client_ip(req) == "198.51.100.5"


def test_carrier_otp_rejection_is_visible_and_counted(fresh_db, monkeypatch):
    from app import auth
    from app.applink.client import LiveApplink
    from app.db.session import session
    from app.db.models import LoginCode
    from fastapi import HTTPException
    from sqlalchemy import select

    phone = "01710000048"
    monkeypatch.setattr(config, "APPLINK_TESTING", True)
    monkeypatch.setattr(config, "APPLINK_TEST_NUMBERS", {phone})
    monkeypatch.setattr(config, "APPLINK_FREE_REGISTRATION_CONFIRMED", True)
    monkeypatch.setattr(auth, "needs_registration", lambda *_: True)
    monkeypatch.setattr(auth, "client", LiveApplink)
    def reject(self, path, body):
        assert path == "/otp/request"
        return {"statusCode": "E8405", "statusDetail": "private"}
    monkeypatch.setattr(LiveApplink, "_post", reject)
    with session() as s:
        with pytest.raises(HTTPException) as error:
            auth.send_code(s, phone, new_village_doctor=True)
        assert "E8405" in error.value.detail and "private" not in error.value.detail
        assert s.scalar(select(LoginCode.used).where(LoginCode.phone == phone))
