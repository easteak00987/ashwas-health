"""Live Applink only texts subscribers: an unsubscribed village doctor signs in with Applink's OTP, which subscribes them."""
from fastapi.testclient import TestClient

from app import auth, config
from app.applink.client import to_tel
from app.db.models import Subscription
from app.db.session import session
from app.main import app

NEW_VD = "01710000077"


class FakeLive:
    def __init__(self, status="UNREGISTERED"):
        self.status, self.sms, self.otp, self.verified, self.stopped = status, [], [], [], []

    def __call__(self, s):
        return self

    def subscription_status(self, to):
        return self.status

    def request_otp(self, to):
        self.otp.append(to)
        return "213561321321613"

    def verify_otp(self, ref, code):
        self.verified.append((ref, code))
        return code == "123564"

    def send_sms(self, to, text, flash=False, case_id=None):
        self.sms.append((to, text))
        return True

    def unsubscribe(self, to):
        self.stopped.append(to)
        return True


def live(monkeypatch, fake):
    monkeypatch.setattr(config, "APPLINK_MODE", "live")
    monkeypatch.setattr(auth, "client", fake)


def test_unsubscribed_village_doctor_gets_applink_otp_not_an_sms(fresh_db, monkeypatch):
    fake = FakeLive()
    live(monkeypatch, fake)
    with session() as s:
        assert auth.send_code(s, NEW_VD, new_village_doctor=True) is None  # the code is never ours to show
        assert fake.otp == [NEW_VD] and fake.sms == []
        assert not auth.consume_code(s, NEW_VD, "000000")
        assert auth.consume_code(s, NEW_VD, "123564")
    assert fake.verified[-1] == ("213561321321613", "123564")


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
