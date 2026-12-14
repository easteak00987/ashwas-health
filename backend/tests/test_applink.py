"""Applink contract details: addressing, the two-step CaaS review fee, and the notification webhooks."""
import pytest
from fastapi.testclient import TestClient

from tests.conftest import sign_in

from app.applink.client import phone_from, to_tel
from app.db.models import Charge
from app.db.session import session
from app.main import app

VD = "01710000001"


@pytest.fixture
def api(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        yield sign_in(c)


def sms(api, phone, text):
    assert api.post("/applink/sms/receive", json={"sourceAddress": to_tel(phone), "message": text}).json()["statusCode"] == "S1000"


def approved_case(api):
    sms(api, VD, "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa")
    case = api.get("/cases").json()[0]
    api.post(f"/cases/{case['id']}/approve", json={})
    return case


def charge():
    with session() as s:
        c = s.query(Charge).one()
        return c.status, c.external_trx_id, c.amount


@pytest.mark.parametrize("prefix", ["tel:+88", "tel:88", "+88", "88", ""])
def test_carrier_number_formats(prefix):
    number = prefix + VD
    assert phone_from(number) == VD
    assert to_tel(number) == to_tel(VD)


def test_addressing_round_trip():
    assert to_tel("01710000001") == "tel:8801710000001"
    assert phone_from(to_tel("01710000001")) == "01710000001"
    assert to_tel("tel:abc123masked") == "tel:abc123masked" and phone_from("tel:abc123masked") == "abc123masked"


def test_review_fee_needs_the_otp(api):
    approved_case(api)
    assert charge()[0] == "otp_sent"  # approving only starts the charge
    msgs = api.get("/demo/outbox", params={"phone": VD}).json()
    otp = next(m for m in msgs if m["channel"] == "otp")["text"].split()[2].rstrip(":")
    assert any("PAY <OTP>" in m["text"] for m in msgs)
    wrong = "0000" if otp != "0000" else "1111"
    sms(api, VD, f"PAY {wrong}")
    assert charge()[0] == "otp_sent" and "mile nai" in api.get("/demo/outbox", params={"phone": VD}).json()[-1]["text"]
    sms(api, VD, f"PAY {otp}")
    assert charge()[0] == "settled"
    sms(api, VD, f"PAY {otp}")  # nothing left to pay, and no second charge
    assert "baki nei" in api.get("/demo/outbox", params={"phone": VD}).json()[-1]["text"]


@pytest.mark.parametrize("paid, expected", [("10.00", "settled"), ("5.00", "failed"), ("11.00", "failed"), ("NaN", "failed")])
def test_charging_notification_settles_once(api, paid, expected):
    approved_case(api)
    trx = charge()[1]
    body = {"externalTrxId": trx, "statusCode": "S1000", "paidAmount": paid, "statusDetail": "done"}
    api.post("/applink/caas/charging-notification", json={**body, "statusCode": "PENDING"})
    assert charge()[0] == "otp_sent"
    api.post("/applink/caas/charging-notification", json=body)
    assert charge()[0] == expected  # paying less than the fee is never treated as paid
    api.post("/applink/caas/charging-notification", json={**body, "statusCode": "E1308"})
    assert charge()[0] == expected  # a later or duplicate notification does not change it


def test_duplicate_mo_sms_is_handled_once(api):
    body = {"sourceAddress": to_tel(VD), "message": "purush 35 jor 2 din dibo napa 500 + ace 500", "requestId": "r-1"}
    api.post("/applink/sms/receive", json=body)
    api.post("/applink/sms/receive", json=body)
    assert len(api.get("/cases").json()) == 1


def test_subscription_notification_updates_mirror_without_logging_password(api):
    r = api.post("/applink/subscription/notify", json={"subscriberId": to_tel(VD), "status": "UNREGISTERED.",
                                                     "frequency": "monthly", "password": "secret-xyz"})
    assert r.json()["statusCode"] == "S1000"
    assert "secret-xyz" not in str(api.get("/audit", params={"limit": 50}).json())


def test_single_notify_url_routes_both_kinds(api):
    approved_case(api)
    trx = charge()[1]
    api.post("/applink/notify", json={"externalTrxId": trx, "statusCode": "S1000", "paidAmount": "10.00"})
    assert charge()[0] == "settled"
    r = api.post("/applink/notify", json={"subscriberId": to_tel(VD), "status": "REGISTERED", "password": "k"})
    assert r.json()["statusCode"] == "S1000"
    assert api.post("/applink/notify", json={"hello": "x"}).status_code == 400


def test_demo_routes_are_not_registered_in_production(monkeypatch):
    from app import config
    from app.main import create_app

    monkeypatch.setattr(config, "SANDBOX", False)
    prod = create_app()
    assert not any(p.startswith("/demo") for p in prod.openapi()["paths"]) and prod.docs_url is None


def test_seed_refuses_outside_sandbox_and_over_real_data(monkeypatch):
    from app import config
    from app.db.models import User
    from app.db.seed import seed
    from app.db.session import session

    monkeypatch.setattr(config, "SANDBOX", False)
    with pytest.raises(RuntimeError):
        seed()
    monkeypatch.setattr(config, "SANDBOX", True)
    seed()
    with session() as s:
        s.add(User(role="doctor", name="Real", phone="01811111111", is_sandbox=False))
        s.commit()
    try:
        with pytest.raises(RuntimeError, match="non-sandbox"):
            seed()
    finally:
        with session() as s:
            s.query(User).filter_by(is_sandbox=False).delete()
            s.commit()


def test_sms_keyword_is_stripped(api, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "APPLINK_SMS_KEYWORD", "ASHWAS")
    sms(api, VD, "ashwas  purush 35 jor 2 din dibo napa 500 + ace 500")
    case = api.get("/cases").json()[0]
    assert case["verdict"] == "AMBER"
    sms(api, "01799999999", "ASHWAS REG Karim Mia Kumarpur")
    assert "shagotom" in api.get("/demo/outbox", params={"phone": "01799999999"}).json()[-1]["text"]


@pytest.mark.parametrize("app_id, key, ok", [
    ("", "", False),
    ("<the applicationId from the dashboard>", "<the key from the email>", False),
    ("APP_000123", "<the key from the email>", False),
    ("APP_000123", "real-key", True),
])
def test_live_mode_needs_real_credentials(monkeypatch, app_id, key, ok):
    from app import config

    monkeypatch.setattr(config, "APPLINK_MODE", "live")
    monkeypatch.setattr(config, "APPLINK_APP_ID", app_id)
    monkeypatch.setattr(config, "APPLINK_API_KEY", key)
    assert (config.live_config_problems() == []) is ok
    if not ok:
        with pytest.raises(RuntimeError, match="APPLINK_MODE=live"):
            with TestClient(app):
                pass


def test_production_refuses_to_start_without_its_safeguards(monkeypatch):
    from app import config

    monkeypatch.setattr(config, "SANDBOX", False)
    monkeypatch.setattr(config, "APPLINK_MODE", "mock")
    monkeypatch.setattr(config, "CLINICAL_RULES_SIGNED_OFF", False)
    monkeypatch.setattr(config, "ALLOW_UNSIGNED_RULES", False)
    monkeypatch.setattr(config, "FACILITIES_FILE", "no-such-file.json")
    problems = " ".join(config.production_problems())
    assert "APPLINK_MODE=live" in problems and "not signed off" in problems and "facility list" in problems
    monkeypatch.setattr(config, "ALLOW_UNSIGNED_RULES", True)
    assert "signed off" not in " ".join(config.production_problems())
def test_limited_production_proxy_and_recipient_guard(monkeypatch):
    from app import config
    from app.applink import client as adapter

    calls = []

    class ProxyClient:
        def __init__(self, **options):
            assert options["proxy"] == "http://proxy.invalid:80"
            assert options["trust_env"] is False

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def post(self, url, *, json):
            calls.append((url, json))
            return adapter.httpx.Response(200, json={"statusCode": "S1000"})

    monkeypatch.setattr(config, "APPLINK_TESTING", True)
    monkeypatch.setattr(config, "APPLINK_TEST_NUMBERS", {"8801710000001"})
    monkeypatch.setattr(config, "APPLINK_PROXY_URL", "http://proxy.invalid:80")
    monkeypatch.setattr(config, "APPLINK_API_KEY", "synthetic-key")
    monkeypatch.setattr(adapter.httpx, "Client", ProxyClient)
    monkeypatch.setattr(adapter.audit, "log", lambda *args: None)
    live = adapter.LiveApplink(None)

    assert not live.send_sms("01710000002", "blocked")
    assert not live.caas_start("01710000001", "10.00", "test")
    assert not live.caas_verify("ref", "123456", "01710000001")
    assert calls == []
    assert live.send_sms("01710000001", "synthetic reply")
    assert len(calls) == 1
    assert calls[0][0].endswith("/sms/send")
    assert calls[0][1]["destinationAddresses"] == ["tel:8801710000001"]


def test_callback_before_local_enrollment(fresh_db):
    from app.applink.subscriptions import synchronize
    from app.db.models import Subscription
    phone = "01700000991"
    with session() as s:
        synchronize(s, phone, "UNREGISTERED")
        s.commit()
    with session() as s:
        synchronize(s, phone, "UNKNOWN", "village_doctor")
        row = s.query(Subscription).filter_by(phone=phone).one()
        assert (row.kind, row.status) == ("village_doctor", "inactive")
        synchronize(s, phone, "REGISTERED")
        assert row.status == "active"


def test_rejected_login_sms_is_counted_but_unusable(fresh_db, monkeypatch):
    from app import auth
    from app.db.models import LoginCode
    from unittest.mock import Mock
    gateway = Mock()
    gateway.send_sms.return_value = False
    monkeypatch.setattr(auth, "client", lambda s: gateway)
    phone = "01700000992"
    with session() as s:
        assert auth.send_code(s, phone, new_village_doctor=True) is None
    with session() as s:
        assert s.query(LoginCode).filter_by(phone=phone).one().used


def test_outbound_only_pauses_incoming_callbacks(api, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "APPLINK_OUTBOUND_ONLY", True)
    for route in ("sms/receive", "subscription/notify", "caas/charging-notification"):
        assert api.post("/applink/" + route, json={}).status_code == 503
