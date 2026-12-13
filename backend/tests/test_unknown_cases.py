from unittest.mock import patch

import pytest

from app.ai import llm
from app.ai.extract import ExtractInfo, extract, merge
from app.ai.schema import Extraction, Symptom
from app.ai.writer import doctor_summary
from app.rules.engine import evaluate_case


@pytest.mark.parametrize("text", [
    "purush 45 bochor chokh lal 3 din, dibo napa 500 3 bar",    # red eye
    "mohila 35 pet e betha 10 din, dibo seclo 20 1 bar",         # 10-day stomach pain
    "purush 60 bochor pa fula 2 shoptaho, dibo napa 500",        # leg swelling 2 weeks
    "mohila 50 bochor ojon kome jacche 2 mash, dibo napa",       # weight loss 2 months
])
def test_unknown_problem_goes_to_a_doctor_not_green(text):
    with patch.object(llm, "available", return_value=False):
        x, info = extract(text)
    r = evaluate_case(x, info.ai_disagrees)
    assert r.verdict == "AMBER" and "AMBER_UNRECOGNISED" in [h.id for h in r.hits]


def green_case(**extra):
    case = dict(patient={"age_years": 3, "weight_kg": 14}, symptoms=[Symptom(name="fever")],
                planned_drugs=[{"raw": "napa syp 7ml 3 bar", "brand": "Napa", "generic": "paracetamol"}], confidence=0.9)
    return Extraction(**{**case, **extra})


def test_known_case_without_concern_stays_green():
    assert evaluate_case(green_case()).verdict == "GREEN"


def test_ai_concern_raises_green_to_amber_and_the_doctor_sees_why():
    x = green_case(concern="Fever with weight loss for 2 months: rule out TB.")
    r = evaluate_case(x)
    assert r.verdict == "AMBER" and "AMBER_AI_CONCERN" in [h.id for h in r.hits]
    assert "rule out TB" in doctor_summary(x, r)


def test_ai_concern_never_lowers_red():
    x = green_case(danger_signs_reported=["convulsions"], concern="Looks mild.")
    assert evaluate_case(x).verdict == "RED"


def test_symptom_outside_the_list_is_kept_for_the_doctor_not_dropped():
    ai = green_case(symptoms=[Symptom(name="fever"), Symptom(name="leg_swelling")])
    x = merge(ai, green_case(), ExtractInfo(source="llm"))
    assert [s.name for s in x.symptoms] == ["fever"] and x.other_problems == ["leg swelling"]
    r = evaluate_case(x)
    assert "AMBER_UNRECOGNISED" in [h.id for h in r.hits]
    assert "leg swelling" in doctor_summary(x, r)
