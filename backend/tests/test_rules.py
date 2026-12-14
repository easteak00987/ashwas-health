import pytest

from app.ai.schema import Extraction
from app.drugs import db
from app.rules import engine
from app.rules.checker import check_reply


def case(age=30, weight=None, symptoms=(), danger=(), drugs=(), months=None, pregnant=None, confidence=0.9, **vitals):
    return Extraction.model_validate({
        "patient": {"age_years": age, "age_months": months, "weight_kg": weight, "pregnant": pregnant},
        "symptoms": [{"name": s} for s in symptoms],
        "danger_signs_reported": list(danger),
        "vitals": vitals,
        "planned_drugs": [{"raw": d[0], "brand": d[0], "dose_text": d[1] if len(d) > 1 else None} for d in drugs],
        "confidence": confidence,
    })


def ids(x, **kw):
    return {h.id for h in engine.evaluate_case(x, **kw).hits}


# ---------- drug database

@pytest.mark.parametrize("raw,generic", [("Napa", "paracetamol"), ("napaa", "paracetamol"), ("zimax", "azithromycin"),
                                         ("Moxacil", "amoxicillin"), ("seclo", "omeprazole"), ("camlodin", "amlodipine"),
                                         ("comet", "metformin"), ("ace", "paracetamol"), ("amoxicilin", "amoxicillin")])
def test_brand_matching(raw, generic):
    assert db.match(raw)[1] == generic


def test_unknown_brand():
    assert db.match("xyzzol") is None
    assert len(db.all_drugs()) >= 40


# ---------- RED rules

@pytest.mark.parametrize("x,rule", [
    (case(age=2, danger=["convulsions"]), "RED_CONVULSIONS"),
    (case(age=70, danger=["unconscious"]), "RED_UNCONSCIOUS_LETHARGIC"),
    (case(age=1, danger=["lethargic"]), "RED_UNCONSCIOUS_LETHARGIC"),
    (case(age=2, danger=["unable_to_drink"]), "RED_CHILD_UNABLE_TO_DRINK"),
    (case(age=3, danger=["vomits_everything"]), "RED_CHILD_VOMITS_EVERYTHING"),
    (case(age=1, danger=["chest_indrawing"]), "RED_CHILD_CHEST_INDRAWING"),
    (case(age=55, danger=["chest_pain"]), "RED_ADULT_CHEST_PAIN"),
    (case(age=65, danger=["stroke_signs"]), "RED_STROKE_SIGNS"),
    (case(age=40, danger=["severe_breathlessness"]), "RED_SEVERE_BREATHLESSNESS"),
    (case(age=40, spo2=86), "RED_SEVERE_BREATHLESSNESS"),
    (case(age=25, pregnant=True, danger=["bleeding"]), "RED_PREGNANCY_BLEEDING_CONVULSIONS"),
    (case(age=60, symptoms=["headache"], bp_sys=190, bp_dia=110), "RED_BP_CRISIS_SYMPTOMS"),
])
def test_red_rules(x, rule):
    r = engine.evaluate_case(x)
    assert rule in {h.id for h in r.hits}
    assert r.verdict == "RED" and r.plan == []


def test_bp_crisis_needs_symptoms():
    assert "RED_BP_CRISIS_SYMPTOMS" not in ids(case(age=60, bp_sys=190, bp_dia=110))


def test_chest_pain_child_is_not_adult_rule():
    assert "RED_ADULT_CHEST_PAIN" not in ids(case(age=6, danger=["chest_pain"]))


# ---------- AMBER rules

def test_pneumonia_wrong_antibiotic_corrected_to_amoxicillin():
    x = case(age=3, weight=12, symptoms=["fever", "cough"], resp_rate=48, drugs=[("zimax", "syp"), ("napa",)])
    r = engine.evaluate_case(x)
    assert r.verdict == "AMBER"
    assert {"AMBER_PNEUMONIA_WRONG_ANTIBIOTIC", "AMBER_WATCH_ANTIBIOTIC"} <= {h.id for h in r.hits}
    assert r.allowed_generics() == {"amoxicillin", "paracetamol"}
    amox = next(i for i in r.plan if i.generic == "amoxicillin")
    assert 25 * 12 <= amox.mg_per_dose <= 45 * 12 and amox.times_per_day == 2 and amox.days == 5


def test_fast_breathing_thresholds():
    assert engine.evaluate_case(case(age=3, weight=12, resp_rate=39)).facts["fast_breathing"] is False
    assert engine.evaluate_case(case(age=3, weight=12, resp_rate=40)).facts["fast_breathing"] is True
    assert engine.evaluate_case(case(age=None, months=6, weight=7, resp_rate=49)).facts["fast_breathing"] is False
    assert engine.evaluate_case(case(age=None, months=6, weight=7, resp_rate=50)).facts["fast_breathing"] is True


def test_pneumonia_no_antibiotic():
    assert "AMBER_PNEUMONIA_NO_ANTIBIOTIC" in ids(case(age=2, weight=11, symptoms=["cough"], resp_rate=45, drugs=[("napa", "5 ml 3 bar")]))


def test_amoxicillin_for_pneumonia_is_green():
    x = case(age=3, weight=12, symptoms=["cough"], resp_rate=45, drugs=[("moxacil", "9.5 ml 2 bar")])
    x.planned_drugs[0].form = "syrup"
    r = engine.evaluate_case(x)
    assert r.verdict == "GREEN", r.hits


def test_antibiotic_without_indication():
    assert "AMBER_ANTIBIOTIC_NO_INDICATION" in ids(case(age=30, symptoms=["fever"], drugs=[("moxacil", "500mg 3 bar")]))


def test_new_chronic_and_multiple_chronic():
    assert "AMBER_NEW_CHRONIC_DRUG" in ids(case(age=68, bp_sys=170, bp_dia=100, drugs=[("amlodipine", "5mg")]))
    assert "AMBER_MULTIPLE_CHRONIC" in ids(case(age=60, bp_sys=165, bp_dia=100, drugs=[("camlodin", "5mg"), ("comet", "500mg 2 bar")]))


def test_dose_out_of_range_child():
    x = case(age=3, weight=14, symptoms=["fever"], drugs=[("napa", "20 ml 3 bar")])
    x.planned_drugs[0].form = "syrup"
    r = engine.evaluate_case(x)
    assert "AMBER_DOSE_OUT_OF_RANGE" in {h.id for h in r.hits}
    para = r.plan[0]
    assert 10 * 14 <= para.mg_per_dose <= 15 * 14


def test_dose_out_of_range_adult_daily_max():
    assert "AMBER_DOSE_OUT_OF_RANGE" in ids(case(age=30, symptoms=["fever"], drugs=[("napa", "1000mg 6 bar")]))


def test_unknown_drug():
    assert "AMBER_UNKNOWN_DRUG" in ids(case(age=30, symptoms=["fever"], drugs=[("xyzzol",)]))


def test_duplicate_napa_ace():
    r = engine.evaluate_case(case(age=35, symptoms=["fever"], drugs=[("napa", "500mg"), ("ace", "500mg")]))
    assert "AMBER_DUPLICATE" in {h.id for h in r.hits}
    assert [i.generic for i in r.plan] == ["paracetamol"]
    assert any("same medicine twice" in n for n in r.notes)


def test_interaction():
    r = engine.evaluate_case(case(age=50, symptoms=["body_ache"], drugs=[("inflam", "400mg 3 bar"), ("clofenac", "50mg 2 bar")]))
    assert "AMBER_INTERACTION" in {h.id for h in r.hits}


def test_pregnancy_and_young_infant_and_confidence():
    assert "AMBER_PREGNANCY" in ids(case(age=24, pregnant=True, symptoms=["fever"]))
    assert "AMBER_YOUNG_INFANT" in ids(case(age=None, months=1, weight=4, symptoms=["fever"]))
    assert "AMBER_LOW_CONFIDENCE" in ids(case(age=30, confidence=0.5))
    assert "AMBER_AI_RULE_DISAGREE" in ids(case(age=30), ai_disagrees=True)
    assert "AMBER_NOT_IMPROVING" in ids(case(age=30, symptoms=["fever", "not_improving"]))
    assert "AMBER_MISSING_INFO" in ids(case(age=3, symptoms=["fever"], drugs=[("napa",)]))


# ---------- GREEN

def test_green_paracetamol_child():
    x = case(age=3, weight=14, symptoms=["fever"], temp_f=101, drugs=[("napa", "7 ml 3 bar")])
    x.planned_drugs[0].form = "syrup"
    r = engine.evaluate_case(x)
    assert r.verdict == "GREEN" and r.hits == []
    assert r.plan[0].ml_per_dose == 7 and r.plan[0].mg_per_dose == 168


def test_recommended_dose_never_exceeds_max():
    item = engine.recommended("paracetamol", db.find("paracetamol", "Napa", "syrup"), True, 14)
    assert item.mg_per_dose <= 15 * 14 and item.ml_per_dose % 0.5 == 0


def test_required_missing():
    assert engine.required_missing(case(age=None)) == ["age"]
    assert engine.required_missing(case(age=3, symptoms=["cough"], drugs=[("napa",)])) == ["weight_kg", "resp_rate"]
    assert engine.required_missing(case(age=60, drugs=[("amlodipine",)])) == ["bp"]


# ---------- vitals

@pytest.mark.parametrize("values,count,verdict", [
    ({"bp_sys": 185, "bp_dia": 100}, 1, "RED"),
    ({"bp_sys": 150, "bp_dia": 125}, 1, "RED"),
    ({"bp_sys": 165, "bp_dia": 100}, 1, "GREEN"),
    ({"bp_sys": 165, "bp_dia": 100}, 2, "AMBER"),
    ({"glucose_mmol": 3.2}, 0, "RED"),
    ({"glucose_mmol": 18}, 0, "AMBER"),
    ({"glucose_mmol": 7}, 0, "GREEN"),
    ({"spo2": 88}, 0, "RED"),
    ({"spo2": 92}, 0, "AMBER"),
    ({"spo2": 97}, 0, "GREEN"),
    ({"temp_f": 103.5}, 0, "AMBER"),
    ({"temp_f": 100}, 0, "GREEN"),
])
def test_vitals(values, count, verdict):
    assert engine.evaluate_vitals("x", values, count).verdict == verdict


# ---------- output checker

def test_checker_blocks_unapproved_drug_and_number():
    x = case(age=3, weight=12, symptoms=["fever", "cough"], resp_rate=48, drugs=[("zimax",), ("napa",)])
    r = engine.evaluate_case(x)
    amox = next(i for i in r.plan if i.generic == "amoxicillin")
    assert check_reply(f"Amoxicillin {engine.fmt(amox.mg_per_dose)} mg 2 bar 5 din. Shishu 12 kg.", r, x) == []
    assert any("zimax" in p.lower() for p in check_reply("Zimax dao", r, x))
    assert any("number 750" in p for p in check_reply("Amoxicillin 750 mg", r, x))


def test_checker_red_allows_no_drug():
    x = case(age=2, danger=["convulsions"])
    r = engine.evaluate_case(x)
    assert check_reply("Ekhoni hospital e niye jan. Ambulance 999", r, x, extra={"999"}) == []
    assert check_reply("Napa diye hospital e jan", r, x) != []
