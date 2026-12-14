"""Deterministic rule engine. It, not the AI, decides RED / AMBER / GREEN, doses and corrections.

Every clinical number lives in backend/data/rules/*.yaml and is NOT YET CLINICALLY VERIFIED: a qualified
doctor must verify against Bangladesh national guidelines and WHO IMCI before any real use.
"""
import math
import re
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import combinations

import yaml

from app.ai.schema import Extraction, PlannedDrug
from app.config import DATA_DIR
from app.drugs import db

RULES_DIR = DATA_DIR / "rules"
ORDER = {"GREEN": 0, "AMBER": 1, "RED": 2}
CHILD_MAX_YEARS = 12
CRISIS_SYMPTOMS = {"headache", "chest_pain", "confusion", "vision_change"}


@lru_cache
def load(name: str):
    return yaml.safe_load((RULES_DIR / name).read_text(encoding="utf-8"))


def doses() -> dict:
    return load("doses.yaml")


def group(name: str) -> set[str]:
    return set(doses()["groups"][name])


# ---------------------------------------------------------------- conditions

OPS = {
    "eq": lambda v, w: v == w, "ne": lambda v, w: v != w, "lt": lambda v, w: v < w, "lte": lambda v, w: v <= w,
    "gt": lambda v, w: v > w, "gte": lambda v, w: v >= w, "in": lambda v, w: v in w,
}


def check(cond: dict, facts: dict) -> bool:
    if "all" in cond:
        return all(check(c, facts) for c in cond["all"])
    if "any" in cond:
        return any(check(c, facts) for c in cond["any"])
    if "not" in cond:
        return not check(cond["not"], facts)
    value = facts.get(cond["fact"])
    for op, want in cond.items():
        if op == "fact":
            continue
        if op == "is":
            return value is want
        if op == "has":
            return want in (value or [])
        if value is None:
            return False
        if not OPS[op](value, want):
            return False
    return True


@dataclass
class RuleHit:
    id: str
    description: str
    verdict: str
    message_key: str
    source: str


def run_rules(file: str, facts: dict) -> list[RuleHit]:
    return [
        RuleHit(r["id"], r["description"], r["verdict"], r["message_key"], r["source"])
        for r in load(file)
        if check(r["condition"], facts)
    ]


# ---------------------------------------------------------------- doses

@dataclass
class PlanItem:
    """One medicine in the plan Ashwas allows: the output checker only lets these through."""
    generic: str
    brand: str | None
    form: str
    mg_per_dose: float | None
    times_per_day: float
    days: float
    ml_per_dose: float | None = None
    tabs_per_dose: float | None = None

    def text(self) -> str:
        name = self.brand or self.generic
        if self.generic == "ors":
            return f"{name}: proti patla paykhanar por"
        amount = (
            f"{fmt(self.ml_per_dose)} ml ({fmt(self.mg_per_dose)} mg)" if self.ml_per_dose
            else f"{fmt(self.tabs_per_dose)} tab ({fmt(self.mg_per_dose)} mg)" if self.tabs_per_dose
            else f"{fmt(self.mg_per_dose)} mg"
        )
        return f"{name} {amount} {fmt(self.times_per_day)} bar {fmt(self.days)} din"

    def numbers(self) -> set[str]:
        return {fmt(n) for n in (self.mg_per_dose, self.times_per_day, self.days, self.ml_per_dose, self.tabs_per_dose) if n}


def fmt(n: float | None) -> str:
    if n is None:
        return ""
    return str(int(n)) if float(n).is_integer() else f"{n:g}"


TIMES_PATTERNS = [
    (r"(\d)\s*\+\s*(\d)\s*\+\s*(\d)", None),
    (r"\b(\d)\s*(?:bar|times|x|bela|baar)\b", None),
    (r"\btds\b|\btid\b", 3), (r"\bbd\b|\bbid\b", 2), (r"\bod\b|\bdaily\b", 1),
    (r"8\s*(?:ghonta|hr|hour)", 3), (r"12\s*(?:ghonta|hr|hour)", 2),
]


def parse_times(text: str) -> float | None:
    t = text.lower()
    for pat, fixed in TIMES_PATTERNS:
        m = re.search(pat, t)
        if m:
            if fixed:
                return fixed
            groups = [int(g) for g in m.groups()]
            return float(sum(1 for g in groups if g > 0) if len(groups) == 3 else groups[0])
    return None


def parse_mg(p: PlannedDrug, drug: db.Drug | None) -> float | None:
    if p.mg_per_dose:
        return p.mg_per_dose
    t = (p.dose_text or "").lower()
    if m := re.search(r"([\d.]+)\s*ml", t):
        return float(m.group(1)) * drug.mg_per_unit if drug and drug.liquid and drug.mg_per_unit else None
    if m := re.search(r"([\d.]+)\s*mg", t):
        return float(m.group(1))
    if m := re.search(r"([\d.]+|half|adha)\s*(?:tab|cap|ta\b|ti\b)", t):
        n = 0.5 if m.group(1) in ("half", "adha") else float(m.group(1))
        return n * drug.mg_per_unit if drug and drug.mg_per_unit and not drug.liquid else None
    return None


@dataclass
class ResolvedDrug:
    planned: PlannedDrug
    generic: str | None
    drug: db.Drug | None
    mg: float | None
    times: float | None


def resolve(p: PlannedDrug, child: bool = False) -> ResolvedDrug:
    # The database decides the generic; the AI's own guess is only used if the DB knows that name.
    hit = db.match(p.brand or "") or db.match(p.raw.split()[0] if p.raw.split() else "") or db.match(p.generic or "")
    generic = hit[1] if hit else None
    brand = p.brand if hit and p.brand and db.match(p.brand) else (hit[0].title() if hit and hit[0] != generic else None)
    drug = db.find(generic, brand, p.form or ("syrup" if child else None)) if generic else None
    times = p.times_per_day or parse_times(p.dose_text or "") or parse_times(p.raw)
    return ResolvedDrug(p, generic, drug, parse_mg(p, drug), times)


def dose_rule(generic: str, child: bool) -> dict | None:
    entry = doses().get(generic)
    return entry and entry.get("child" if child else "adult")


def recommended(generic: str, drug: db.Drug | None, child: bool, weight: float | None) -> PlanItem | None:
    rule = dose_rule(generic, child)
    if not rule:
        return None
    form = drug.form if drug else ("syrup" if child else "tablet")
    brand = drug.brand if drug else None
    if rule.get("any_dose"):
        return PlanItem(generic, brand, form, None, 0, 0)
    if child:
        if not weight:
            return None
        target = rule["rec_mg_kg"] * weight
        if drug and drug.liquid and drug.mg_per_unit:
            ml = math.floor(target / drug.mg_per_unit * 2) / 2  # round down to 0.5 ml so we never exceed the max
            return PlanItem(generic, brand, form, round(ml * drug.mg_per_unit, 1), rule["times"], rule["days"], ml_per_dose=ml)
        return PlanItem(generic, brand, form, round(target), rule["times"], rule["days"])
    mg = rule["rec_mg"]
    tabs = mg / drug.mg_per_unit if drug and drug.mg_per_unit and not drug.liquid else None
    if tabs and (tabs * 2) % 1:
        tabs = None  # only whole or half tablets
    return PlanItem(generic, brand, form, mg, rule["times"], rule["days"], tabs_per_dose=tabs)


def dose_problem(r: ResolvedDrug, child: bool, weight: float | None) -> str | None:
    rule = dose_rule(r.generic, child)
    if rule is None:
        return f"{r.generic}: no {'child' if child else 'adult'} dose in the Ashwas table"
    if rule.get("any_dose") or r.mg is None:
        return None
    times = r.times or rule["times"]
    if child:
        if not weight:
            return None
        per_kg = r.mg / weight
        if per_kg < rule["min_mg_kg"] * 0.95 or per_kg > rule["max_mg_kg"] * 1.05:
            return f"{r.generic}: {fmt(round(per_kg, 1))} mg/kg per dose, range {fmt(rule['min_mg_kg'])}-{fmt(rule['max_mg_kg'])}"
        if per_kg * times > rule["max_mg_kg_day"] * 1.05:
            return f"{r.generic}: {fmt(round(per_kg * times, 1))} mg/kg per day, max {fmt(rule['max_mg_kg_day'])}"
        return None
    if r.mg < rule["min_mg"] or r.mg > rule["max_mg"]:
        return f"{r.generic}: {fmt(r.mg)} mg per dose, range {fmt(rule['min_mg'])}-{fmt(rule['max_mg'])}"
    if r.mg * times > rule["max_mg_day"]:
        return f"{r.generic}: {fmt(r.mg * times)} mg per day, max {fmt(rule['max_mg_day'])}"
    return None


# ---------------------------------------------------------------- facts

def required_missing(x: Extraction) -> list[str]:
    """Fields the case needs before rules can run (the conversation asks for these)."""
    missing = []
    age = x.age_in_years()
    if age is None:
        return ["age"]
    child = age < CHILD_MAX_YEARS
    if child and x.planned_drugs and not x.patient.weight_kg:
        missing.append("weight_kg")
    names = {s.name for s in x.symptoms}
    if age < 5 and names & {"cough", "fast_breathing"} and x.vitals.resp_rate is None:
        missing.append("resp_rate")
    resolved = [resolve(p).generic for p in x.planned_drugs]
    if any(g in ("amlodipine", "losartan") for g in resolved) and x.vitals.bp_sys is None:
        missing.append("bp")
    return missing


def compute_facts(x: Extraction, resolved: list[ResolvedDrug], ai_disagrees: bool = False) -> dict:
    age = x.age_in_years()
    child = age is not None and age < CHILD_MAX_YEARS
    months = age * 12 if age is not None else None
    symptoms = {s.name for s in x.symptoms}
    danger = set(x.danger_signs_reported)
    rr = x.vitals.resp_rate
    fast = False
    if months is not None and months < 60:
        if rr is not None:
            fast = (2 <= months < 12 and rr >= 50) or (12 <= months < 60 and rr >= 40)
        else:
            fast = "fast_breathing" in symptoms
    generics = [r.generic for r in resolved if r.generic]
    antibiotics = [g for g in generics if g in group("antibiotic")]
    indicated = all(
        any((fast if f == "fast_breathing" else f in symptoms) for f in doses()["indications"].get(g, []))
        for g in antibiotics
    )
    seen, dups = set(), []
    for g in generics:
        (dups.append(g) if g in seen else seen.add(g))
    pairs = {frozenset((i["a"], i["b"])): i["why"] for i in load("interactions.yaml")}
    interactions = [pairs[frozenset(p)] for p in combinations(set(generics), 2) if frozenset(p) in pairs]
    issues = [p for r in resolved if r.generic and (p := dose_problem(r, child, x.patient.weight_kg))]
    return {
        "age_years": age, "age_months": months, "is_child": child if age is not None else None,
        "sex": x.patient.sex, "pregnant": bool(x.patient.pregnant), "weight_kg": x.patient.weight_kg,
        "danger_signs": sorted(danger), "symptoms": sorted(symptoms),
        **x.vitals.model_dump(),
        "fast_breathing": fast,
        "crisis_symptom": bool((symptoms | danger) & CRISIS_SYMPTOMS),
        "antibiotic_planned": bool(antibiotics),
        "amoxicillin_planned": "amoxicillin" in generics,
        "watch_antibiotic_planned": any(db.aware_class(g) in ("Watch", "Reserve") for g in antibiotics),
        "antibiotic_indicated": indicated,
        "chronic_count": sum(1 for g in set(generics) if g in group("chronic")),
        "unknown_drug_count": sum(1 for r in resolved if not r.generic),
        "duplicate_count": len(dups), "duplicates": dups,
        "interaction_count": len(interactions), "interactions": interactions,
        "dose_issue_count": len(issues), "dose_issues": issues,
        "confidence": x.confidence,
        "ai_disagrees": ai_disagrees,
        # Unknown is not the same as fine: nothing recognised, or something the rules don't cover.
        "unrecognised": not (symptoms or danger) or bool(x.other_problems),
        "ai_concern": bool(x.concern),
        "missing_count": len(required_missing(x)),
    }


# ---------------------------------------------------------------- evaluate

@dataclass
class Result:
    verdict: str
    hits: list[RuleHit]
    plan: list[PlanItem]
    notes: list[str] = field(default_factory=list)
    facts: dict = field(default_factory=dict)

    def allowed_generics(self) -> set[str]:
        return {i.generic for i in self.plan}

    def allowed_numbers(self) -> set[str]:
        return set().union(*(i.numbers() for i in self.plan)) if self.plan else set()


def worst(hits: list[RuleHit]) -> str:
    return max((h.verdict for h in hits), key=ORDER.get, default="GREEN")


def evaluate_case(x: Extraction, ai_disagrees: bool = False) -> Result:
    age = x.age_in_years()
    resolved = [resolve(p, age is not None and age < CHILD_MAX_YEARS) for p in x.planned_drugs]
    facts = compute_facts(x, resolved, ai_disagrees)
    hits = run_rules("case_rules.yaml", facts)
    verdict = worst(hits)
    if verdict == "RED":
        return Result(verdict, hits, [], ["Refer now. Do not wait for medicine."], facts)
    return Result(verdict, hits, *build_plan(resolved, facts, x.patient.weight_kg), facts)


def build_plan(resolved: list[ResolvedDrug], facts: dict, weight: float | None) -> tuple[list[PlanItem], list[str]]:
    """The plan Ashwas suggests: planned drugs, corrected by the rules (dups, doses, first-line antibiotic)."""
    child = bool(facts["is_child"])
    plan, notes, used = [], [], set()
    for r in resolved:
        name = r.planned.brand or r.planned.raw
        if not r.generic:
            notes.append(f"'{r.planned.raw}' not in drug list: doctor to check")
            continue
        if r.generic in used:
            notes.append(f"{name} is {r.generic} again: same medicine twice, give only one")
            continue
        if facts["fast_breathing"] and r.generic in group("antibiotic") and r.generic != "amoxicillin":
            notes.append(f"Fast breathing = pneumonia sign: guideline first-line is amoxicillin, not {r.generic}")
            continue
        used.add(r.generic)
        problem = dose_problem(r, child, weight)
        rule = dose_rule(r.generic, child)
        if problem or r.mg is None or rule is None:
            item = recommended(r.generic, r.drug, child, weight)
            if item and not r.planned.brand:
                item.brand = None
            if problem:
                notes.append(f"Dose: {problem}")
            if item:
                plan.append(item)
            continue
        times = r.times or rule.get("times", 1)
        ml = r.mg / r.drug.mg_per_unit if r.drug and r.drug.liquid and r.drug.mg_per_unit else None
        tabs = r.mg / r.drug.mg_per_unit if r.drug and not r.drug.liquid and r.drug.mg_per_unit else None
        plan.append(PlanItem(r.generic, r.drug.brand if r.drug and r.planned.brand else None, r.drug.form if r.drug else "",
                             round(r.mg, 1), times, r.planned.days or rule.get("days", 3),
                             ml_per_dose=ml and round(ml, 1), tabs_per_dose=tabs and round(tabs, 2)))
    if facts["fast_breathing"] and "amoxicillin" not in used:
        item = recommended("amoxicillin", db.find("amoxicillin", form="syrup" if child else "capsule"), child, weight)
        if item:
            plan.append(item)
    for why in facts["interactions"]:
        notes.append(f"Interaction: {why}")
    return plan, notes


def evaluate_vitals(kind: str, values: dict, high_bp_count: int = 0) -> Result:
    facts = {"bp_sys": None, "bp_dia": None, "glucose_mmol": None, "spo2": None, "temp_f": None, **values, "high_bp_count": high_bp_count}
    hits = run_rules("vitals_rules.yaml", facts)
    return Result(worst(hits), hits, [], [], facts)
