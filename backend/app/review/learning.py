"""What each village doctor learns from doctor-reviewed cases.

Only mistakes in the village doctor's plan count (data/rules/lessons.yaml). Learning is measured by behaviour:
a later case where the same mistake was possible, and the plan was right. No AI decides what was learned.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.schema import Extraction
from app.db.models import Case, ExtractionRow, RuleHitRow
from app.rules import engine


def topics() -> dict:
    return engine.load("lessons.yaml")


def lesson(rule_ids: set[str]) -> str | None:
    """One line for the first plan mistake among these rules, or None if the plan had none."""
    for t in topics().values():
        for r in t["rules"]:
            if r in rule_ids:
                return t["lesson"][r]
    return None


def _could_happen(topic: str, x: Extraction, facts: dict) -> bool:
    """Was this mistake possible in the case? Only such cases show whether it was learned."""
    if topic == "antibiotic":
        return facts["antibiotic_planned"] or facts["fast_breathing"]
    if topic == "dose":
        return len(x.planned_drugs) >= 1
    return len(x.planned_drugs) >= 2  # duplicate, interaction


def record(s: Session, village_doctor_id: int) -> list[dict]:
    """Per topic, in case order: mistakes, and later cases where the same mistake was possible but not made."""
    cases = s.scalars(select(Case).where(Case.village_doctor_id == village_doctor_id, Case.verdict.is_not(None),
                                         Case.verdict != "RED").order_by(Case.created_at, Case.id)).all()
    all_topics = topics()
    seen = {t: {"topic": t, "title": v["title"], "mistakes": 0, "right_since_last": 0, "repeated_after_lesson": 0}
            for t, v in all_topics.items()}
    for case in cases:  # shortcut: one pass per call over a doctor's cases; cache it if one doctor reaches thousands
        data = s.scalar(select(ExtractionRow.data).where(ExtractionRow.case_id == case.id).order_by(ExtractionRow.id.desc()))
        if data is None:
            continue
        x = Extraction(**data)
        facts = engine.evaluate_case(x).facts
        hits = set(s.scalars(select(RuleHitRow.rule_id).where(RuleHitRow.case_id == case.id)))
        for t, v in all_topics.items():
            row = seen[t]
            if hits & set(v["rules"]):
                row["repeated_after_lesson"] += row["mistakes"] > 0
                row["mistakes"] += 1
                row["right_since_last"] = 0
            elif row["mistakes"] and _could_happen(t, x, facts):
                row["right_since_last"] += 1
    return [r for r in seen.values() if r["mistakes"]]
