"""Live Applink only texts subscribers. An unsubscribed number is asked to subscribe (Applink texts "reply A")."""
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import auth, config
from app.applink.client import to_tel
from app.db.models import Subscription
from app.db.session import session
from app.main import app

NEW_VD = "01710000077"


class FakeLive:
    def __init__(self, status="UNREGISTERED"):
        self.status, self.sms, self.otp, self.subscribed, self.stopped = status, [], [], [], []

    def __call__(self, s):
        return self

    def subscription_status(self, to):
        return self.status

    def request_otp(self, to):
        self.otp.append(to)
        return "213561321321613"

    def subscribe(self, to):
        self.subscribed.append(to)
        return "PENDING CONFIRMATION"

    def send_sms(self, to, text, flash=False, case_id=None):
        self.sms.append((to, text))
        return True

    def unsubscribe(self, to):
        self.stopped.append(to)
        return True


def live(monkeypatch, fake):
    monkeypatch.setattr(config, "APPLINK_MODE", "live")
    monkeypatch.setattr(auth, "client", fake)


def test_unsubscribed_village_doctor_is_asked_to_reply_a(fresh_db, monkeypatch):
    fake = FakeLive()
    live(monkeypatch, fake)
    with session() as s:
        with pytest.raises(HTTPException) as e:
            auth.send_code(s, NEW_VD, new_village_doctor=True)
        assert e.value.status_code == 409 and "reply A" in e.value.detail
        assert fake.subscribed == [NEW_VD] and fake.sms == [] and fake.otp == []  # Applink's OTP opt-in is off
        assert not auth.consume_code(s, NEW_VD, "000000")


def test_enroll_asks_applink_to_subscribe_only_when_needed(fresh_db, monkeypatch):
    from app.applink import subscriptions

    for status, asked in (("UNREGISTERED", True), ("REGISTERED", False)):
        fake = FakeLive(status)
        monkeypatch.setattr(config, "APPLINK_MODE", "live")
        monkeypatch.setattr(subscriptions, "client", fake)
        with session() as s:
            assert subscriptions.enroll(s, NEW_VD, "village_doctor") is (not asked)
            assert fake.subscribed == ([NEW_VD] if asked else [])
            assert s.query(Subscription).filter_by(phone=NEW_VD).one().status == ("pending" if asked else "active")
            s.rollback()


def test_subscribed_village_doctor_and_doctors_keep_the_sms_code(fresh_db, monkeypatch):
    fake = FakeLive(status="REGISTERED")
    live(monkeypatch, fake)
    with session() as s:
        code = auth.send_code(s, NEW_VD, new_village_doctor=True)
        assert code and fake.otp == [] and code in fake.sms[0][1]
        assert not auth.needs_subscription(s, "01710000091", False)  # an MBBS doctor is never subscribed by sign-in


def test_mock_mode_is_unchanged(fresh_db):
    with session() as s:
        assert not auth.needs_subscription(s, NEW_VD, True)


def test_village_doctor_stop_ends_the_subscription_and_is_not_a_case(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        sms = lambda text: c.post("/applink/sms/receive", json={"sourceAddress": to_tel(NEW_VD), "message": text})
        sms("REG Rahim Kumarpur")
        sms("STOP")
    with session() as s:
        subs = s.query(Subscription).filter_by(phone=NEW_VD).all()
        assert subs and all(sub.status == "inactive" for sub in subs)
        from app.db.models import Case, VillageDoctor
        vd = s.query(VillageDoctor).filter_by(phone=NEW_VD).one()
        assert s.query(Case).filter_by(village_doctor_id=vd.id).count() == 0
