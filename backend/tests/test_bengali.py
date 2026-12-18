"""Bengali messages for patients and families: numerals, templates, language choice, and the AI left untouched."""
from app import config
from app.applink.client import parts
from app.kemon_achen import messages as M
from tests.test_kemon_achen import PATIENT, SON, VD, api, enrol, inbox, sms, ussd  # noqa: F401

DIGITS = set("0123456789")


def test_bengali_digits_become_ascii():
    assert M.ascii_digits("৩") == "3"
    assert M.ascii_digits("BP ১৬৫/১০০") == "BP 165/100"
    assert M.ascii_digits("সুগার ৭.৫") == "সুগার 7.5"


def test_ucs2_segments():
    assert parts("a" * 160) == 1 and parts("a" * 161) == 2
    assert parts("আ" * 70) == 1 and parts("আ" * 71) == 2 and parts("আ" * 134) == 2


def test_every_template_has_all_languages_and_keeps_values():
    values = {"dose": "Amlodipine 5mg", "name": "Rahima", "facility": "Upazila Health Complex", "what": "x",
              "reading": "BP 165/100", "phone": "01710000002", "items": "Amlodipine 5mg 1 bar 30 din"}
    for key, t in M.T.items():
        assert set(t) == set(M.LANGS), key
        for lang in M.LANGS:
            text = M.text(lang, key, **values)
            for name, v in values.items():  # names, doses, readings and phones pass through unchanged
                if "{" + name + "}" in t["banglish"]:
                    assert v in text, (key, lang, name)
            for fixed in ("999", "16263", "STOP", "MUCHUN", "SUMMARY"):  # emergency numbers and commands
                if fixed in t["banglish"]:
                    assert fixed in text, (key, lang, fixed)


def test_patient_switches_to_bangla_and_answers_in_bengali_digits(api):
    enrol(api)
    sms(api, PATIENT, "BANGLA")
    assert "বাংলায়" in inbox(api, PATIENT)[-1]["text"]
    api.post("/demo/advance", json={"hours": 24})
    reminder = inbox(api, PATIENT)[-1]
    assert reminder["channel"] == "flash" and "ওষুধ খাওয়ার সময় হয়েছে" in reminder["text"]
    assert "amlodipine" in reminder["text"].lower()  # drug and dose are never translated
    sms(api, PATIENT, "৩")  # Bengali 3 = taken
    reply = inbox(api, PATIENT)[-1]["text"]
    assert reply.startswith("ধন্যবাদ। ওষুধ খাওয়ার তথ্য সংরক্ষণ করা হয়েছে।")
    sms(api, PATIENT, "১")  # first option of the daily question: fine
    assert "ভালো থাকুন" in inbox(api, PATIENT)[-1]["text"]


def test_bengali_reading_digits_are_recorded_once(api):
    enrol(api)
    sms(api, PATIENT, "১৬২/৯৬")
    assert "BP 162/96" in inbox(api, PATIENT)[-1]["text"]
    sms(api, PATIENT, "162/96")
    assert "BP 162/96" in inbox(api, PATIENT)[-1]["text"]
    # second high reading in a week goes to the village doctor: both spellings counted as readings
    assert "BP 162/96" in inbox(api, VD)[-1]["text"]


def test_family_gets_alerts_in_their_language_while_village_doctor_keeps_banglish(api):
    enrol(api)
    sms(api, SON, "ENGLISH")
    assert "English" in inbox(api, SON)[-1]["text"]
    api.post("/demo/advance", json={"hours": 24})
    sms(api, PATIENT, "2")
    sms(api, PATIENT, "1")  # matha ghora
    assert inbox(api, SON)[-1]["text"] == "Kemon Achen: Rahima reports dizziness. Their village doctor has been told too."
    assert "matha ghora" in inbox(api, VD)[-1]["text"]


def test_stop_in_bengali(api):
    enrol(api)
    sms(api, PATIENT, "বন্ধ")
    assert "bondho holo" in inbox(api, PATIENT)[-1]["text"]
    assert not api.get("/kemon/patients").json()[0]["enrolled"]


def test_ussd_language_menu_and_bengali_screens(api):
    enrol(api)
    assert "8 Bhasha" in ussd(api, "u1", PATIENT, "")["text"]
    ussd(api, "u1", PATIENT, "8")
    assert "বাংলায়" in ussd(api, "u1", PATIENT, "1")["text"]
    root = ussd(api, "u2", PATIENT, "")["text"]
    assert "১. আমার ওষুধ" in root and "৮. ভাষা পরিবর্তন" in root
    assert "amlodipine" in ussd(api, "u2", PATIENT, "১")["text"].lower()
    ussd(api, "u3", PATIENT, "")
    ussd(api, "u3", PATIENT, "৪")
    ussd(api, "u3", PATIENT, "১")
    end = ussd(api, "u3", PATIENT, "১৫০/৯০")
    assert end["ussd_op"] == "mt-fin" and "BP 150/90" in end["text"]


def test_live_mode_never_sends_bengali_until_applink_confirms(api, monkeypatch):
    enrol(api)
    sms(api, PATIENT, "BANGLA")
    monkeypatch.setattr(config, "UNICODE_SMS", False)
    from app.db.session import session

    with session() as s:
        assert M.lang_of(s, PATIENT) == "banglish"
        assert M.say(s, PATIENT, "taken").isascii()


def test_free_text_reaches_the_ai_unchanged(api, monkeypatch):
    from app.ai import writer

    seen = []
    monkeypatch.setattr(writer, "interpret_checkin", lambda t: (seen.append(t), ("fine", "fallback"))[1])
    enrol(api)
    sms(api, PATIENT, "আজ ৩ বার মাথা ঘুরেছে")
    assert seen == ["আজ ৩ বার মাথা ঘুরেছে"]  # no digit or word normalisation before the AI


def test_village_doctor_case_text_is_not_normalised(api):
    from sqlalchemy import select

    from app.db.models import Case
    from app.db.session import session

    text = "মেয়ে ৩ বছর ১২ কেজি জ্বর ২ দিন দিবো নাপা সিরাপ"
    sms(api, VD, text)
    with session() as s:
        assert s.scalars(select(Case.raw_text)).all()[-1] == text  # the AI reads exactly what the doctor typed


def test_bengali_digit_phone_is_the_same_person(api):
    from app import auth

    assert auth.normalize_phone("০১৭১০০০০০০২") == "01710000002"
    enrol(api)
    sms(api, VD, "KA ০১৭১০০০০০০২ ০১৭১০০০০০০৩ Rahima")  # same patient typed in Bengali digits: no second record
    assert len(api.get("/kemon/patients").json()) == 1
