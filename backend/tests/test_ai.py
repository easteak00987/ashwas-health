import pytest

from app.ai import extract as extract_mod
from app.ai import fallback, llm, writer
from app.ai.schema import Extraction
from app.rules import engine
from app.rules.checker import check_reply
from app.referral.directory import nearest

SCENARIOS = {
    "green": "chele 3 bochor 14kg jor 2 din 101 kashi nai, dibo napa syp 7ml 3 bar",
    "amber": "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa",
    "red": "chele 2 bochor khichuni, kichu khete parche na",
    "dup": "purush 35 jor 2 din dibo napa 500 + ace 500",
    "htn": "mohila 68 matha ghora matha betha BP 170/100 dibo amlodipine 5mg",
    "bangla": "মেয়ে ৪ বছর ১৫ কেজি জ্বর ২ দিন ১০১ দিবো নাপা সিরাপ ৭ মিলি ৩ বার",
}


def test_no_key_means_fallback():
    assert not llm.available()
    x, info = extract_mod.extract(SCENARIOS["amber"])
    assert info.source == "fallback" and x.patient.weight_kg == 12


@pytest.mark.parametrize("name", SCENARIOS)
def test_template_replies_pass_output_checker(name):
    x = fallback.extract(SCENARIOS[name])
    r = engine.evaluate_case(x)
    fac = nearest("Kumarpur")
    text, info = writer.write_reply("KQTRM", r, x, fac)
    assert info.source == "template"
    assert check_reply(text, r, x, writer.extra_numbers("KQTRM", fac)) == [], text
    assert len(text) <= 3 * 160


def test_llm_reply_with_unapproved_drug_falls_back_to_template(monkeypatch):
    x = fallback.extract(SCENARIOS["amber"])
    r = engine.evaluate_case(x)
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "complete_text", lambda *a, **k: ("Ashwas KQTRM: AMBER. Zimax 200 mg dao.", llm.Meta("x", "m", 5, True)))
    text, info = writer.write_reply("KQTRM", r, x)
    assert info.source == "template" and info.rejected
    assert "zimax" not in text.lower()


def test_llm_reply_that_passes_is_used(monkeypatch):
    x = fallback.extract(SCENARIOS["green"])
    r = engine.evaluate_case(x)
    good = f"Ashwas KQTRM: GREEN. Plan thik. {writer.plan_text(r)}."
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "complete_text", lambda *a, **k: (good, llm.Meta("x", "m", 5, True)))
    assert writer.write_reply("KQTRM", r, x) == (good, writer.WriteInfo("llm", "m", "reply_v1", 5))


def test_llm_extraction_missing_danger_sign_is_merged_and_flagged(monkeypatch):
    ai = Extraction.model_validate({"patient": {"age_years": 2}, "confidence": 0.95})
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: (ai.model_copy(deep=True), llm.Meta("x", "m", 5, True)))
    x, info = extract_mod.extract(SCENARIOS["red"])
    assert info.source == "llm" and info.ai_disagrees
    assert "convulsions" in x.danger_signs_reported
    assert engine.evaluate_case(x, ai_disagrees=True).verdict == "RED"


def test_llm_extraction_failure_retries_then_falls_back(monkeypatch):
    calls = []
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: (calls.append(1), (None, llm.Meta("x", "m", 5, False, "bad json")))[1])
    x, info = extract_mod.extract(SCENARIOS["dup"])
    assert len(calls) == 2 and info.source == "fallback" and len(x.planned_drugs) == 2


@pytest.mark.parametrize("text,cat", [("3", "taken"), ("1", "fine"), ("2", "kharap"), ("matha ghora", "dizziness"),
                                      ("buke betha korche", "chest_pain"), ("kheyechi", "taken"), ("hmm ok", "other")])
def test_interpret_checkin(text, cat):
    assert writer.interpret_checkin(text)[0] == ("unwell" if cat == "kharap" else cat)


def test_doctor_summary_and_weekly():
    x = fallback.extract(SCENARIOS["amber"])
    s = writer.doctor_summary(x, engine.evaluate_case(x), "Rafiq Mia")
    assert "3y F 12 kg" in s and "RR 48/min" in s and 3 <= len(s.splitlines()) <= 5
    text, src = writer.weekly_summary("Rahima", 6, 7, ["Mon"], ["BP 150/95"], ["amlodipine"])
    assert src == "template" and "6/7" in text


def test_bangla_precomposed_letters_are_read_like_the_decomposed_ones():
    from app.ai.fallback import extract

    for word in ("মেয়ে", "মে\u09dfে"):  # য as য+়, and the single precomposed য়
        assert extract(word + " ৩ বছর জ্বর").patient.sex == "F"
