"""Live Applink only texts registered numbers. A new number registers with Applink's OTP, or by "reply A" where that is off."""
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
    def __init__(self, status="UNREGISTERED", otp_on=True):
        self.otp_on = otp_on
        self.status, self.sms, self.otp, self.subscribed, self.stopped = status, [], [], [], []

    def __call__(self, s):
        return self

    def subscription_status(self, to):
        return self.status

    def request_otp(self, to):
        self.otp.append(to)
        return "213561321321613" if self.otp_on else ""

    def verify_otp(self, ref, code):
        if (ref, code.strip()) != ("213561321321613", "123564"):
            return False
        self.status = "REGISTERED"
        return True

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


def test_new_number_registers_with_applinks_otp(fresh_db, monkeypatch):
    from app.applink import subscriptions
    from app.conversation import sms as sms_router

    fake = FakeLive()
    live(monkeypatch, fake)
    monkeypatch.setattr(subscriptions, "client", fake)
    monkeypatch.setattr(sms_router, "client", fake)
    form = ("Rahim Uddin", "Kumarpur", "Kumarpur")
    with session() as s:
        assert auth.send_code(s, NEW_VD, new_village_doctor=True) is None  # Applink texts it, so we never show it
        assert fake.otp == [NEW_VD] and fake.sms == [] and fake.subscribed == []
        assert auth.check_code(s, NEW_VD, "000000", form) is None
        user = auth.check_code(s, NEW_VD, "123564", form)
        assert user.role == "village" and user.phone == NEW_VD
        assert fake.subscribed == [] and "shagotom" in fake.sms[0][1]  # registered, so the welcome SMS may go out
        assert s.query(Subscription).filter_by(phone=NEW_VD).one().status == "active"
        assert auth.check_code(s, NEW_VD, "123564", form) is None  # one use only


def test_applink_otp_guesses_are_capped(fresh_db, monkeypatch):
    fake = FakeLive()
    live(monkeypatch, fake)
    with session() as s:
        auth.send_code(s, NEW_VD, new_village_doctor=True)
        for _ in range(auth.MAX_TRIES):
            assert not auth.consume_code(s, NEW_VD, "000000")
        assert not auth.consume_code(s, NEW_VD, "123564")


def test_a_number_applink_refuses_gets_an_error_not_a_false_promise(fresh_db, monkeypatch):
    fake = FakeLive(otp_on=False)
    fake.subscribe = lambda to: ""
    live(monkeypatch, fake)
    with session() as s, pytest.raises(HTTPException) as e:
        auth.send_code(s, NEW_VD, new_village_doctor=True)
    assert e.value.status_code == 503


def test_village_doctor_is_told_to_join_by_sms_when_no_otp_comes(fresh_db, monkeypatch):
    fake = FakeLive(otp_on=False)
    live(monkeypatch, fake)
    with session() as s:
        with pytest.raises(HTTPException) as e:
            auth.send_code(s, NEW_VD, new_village_doctor=True)
        assert e.value.status_code == 503 and "START ashwassms" in e.value.detail
        assert fake.subscribed == [] and fake.sms == []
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


def test_registered_numbers_keep_the_sms_code(fresh_db, monkeypatch):
    fake = FakeLive(status="REGISTERED")
    live(monkeypatch, fake)
    with session() as s:
        code = auth.send_code(s, NEW_VD, new_village_doctor=True)
        assert code and fake.otp == [] and code in fake.sms[0][1]


def test_mock_mode_is_unchanged(fresh_db):
    with session() as s:
        assert not auth.needs_registration(s, NEW_VD)


def test_mbbs_doctor_is_never_sent_the_reply_a_subscription(fresh_db, monkeypatch):
    fake = FakeLive(otp_on=False)
    live(monkeypatch, fake)
    with session() as s:
        auth.send_code(s, "01710000091")
        assert fake.subscribed == []


def test_registered_patient_consents_with_our_own_code(fresh_db, monkeypatch):
    import re

    from app.applink import subscriptions
    from app.db.models import Case, Patient, VillageDoctor
    from app.kemon_achen import service as ka

    fake = FakeLive("REGISTERED", otp_on=False)
    live(monkeypatch, fake)
    monkeypatch.setattr(ka, "client", fake)
    monkeypatch.setattr(subscriptions, "client", fake)
    with session() as s:
        vd = s.query(VillageDoctor).first()
        case = Case(code="KQTRM", village_doctor_id=vd.id, status="green", verdict="GREEN", extraction={},
                    plan=[{"generic": "paracetamol", "brand": "Napa", "form": "tablet", "mg_per_dose": 500, "times_per_day": 3, "days": 3}])
        s.add(case)
        s.flush()
        ka.start_enrolment(s, vd, f"KA {NEW_VD} 01710000078", case)
        code = re.search(r"\d{6}", next(text for to, text in fake.sms if to == NEW_VD)).group()
        p = s.query(Patient).filter_by(phone=NEW_VD).one()
        ka.verify_consent(s, p, "000000" if code != "000000" else "111111")
        assert not p.enrolled
        ka.verify_consent(s, p, code)
        assert p.enrolled
        s.rollback()


def test_live_sms_that_want_an_answer_say_where_to_send_it(monkeypatch):
    from app.applink.client import with_reply_hint

    assert with_reply_hint("Rogir ojon koto?") == "Rogir ojon koto?"  # no keyword, as in the sandbox
    monkeypatch.setattr(config, "APPLINK_SMS_KEYWORD", "ashwassms")
    assert "ashwassms <uttor> likhe 21213" in with_reply_hint("Rogir ojon koto?")
    for text in ("Ashwas sign-in code: 123456. Valid 5 minutes.", "Ashwas KQTRM: RED! Ekhoni hospital e pathan."):
        assert with_reply_hint(text) == text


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
