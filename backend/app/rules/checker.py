"""Output checker: blocks any reply that names a drug or a number the rule engine did not allow."""
import re

from app.ai.schema import Extraction
from app.drugs import db
from app.rules.engine import Result, fmt

DOSE_NUMBER = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|ml|tabs?|tablet|caps?|capsule|bar|times|din|days?)\b", re.I)


def case_numbers(x: Extraction) -> set[str]:
    vals = [*x.patient.model_dump(exclude={"sex", "pregnant"}).values(), *x.vitals.model_dump().values()]
    vals += [s.duration_days for s in x.symptoms]
    return {fmt(v) for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)}


def check_reply(text: str, result: Result, x: Extraction, extra: set[str] = frozenset()) -> list[str]:
    """Return a list of problems; an empty list means the reply is safe to send."""
    problems = []
    lower = text.lower()
    allowed = result.allowed_generics()
    for d in db.all_drugs():
        for name in {d.brand, d.generic}:
            if re.search(rf"(?<![a-z]){re.escape(name.lower())}(?![a-z])", lower) and d.generic not in allowed:
                problems.append(f"mentions {name} ({d.generic}), not in the allowed plan")
    ok_numbers = result.allowed_numbers() | case_numbers(x) | {fmt(float(n)) for n in extra if re.fullmatch(r"[\d.]+", n)}
    for n in re.findall(r"\d+(?:\.\d+)?", text):
        if fmt(float(n)) not in ok_numbers:
            problems.append(f"number {n} not allowed")
    # A number written as a dose (mg, ml, tablets, times, days) must come from the plan itself, not from
    # the case (age, weight, temperature), so "12 ml" cannot slip through just because the child is 12 kg.
    plan_numbers = result.allowed_numbers()
    for n, unit in DOSE_NUMBER.findall(text):
        if fmt(float(n)) not in plan_numbers:
            problems.append(f"dose {n} {unit} not in the allowed plan")
    return sorted(set(problems))


def check_rewrite(original: str, text: str) -> list[str]:
    """A rewrite of the doctor's plan may name only the medicines and numbers the doctor wrote."""
    def generics(t: str) -> set[str]:
        t = t.lower()
        return {d.generic for d in db.all_drugs() for name in {d.brand, d.generic}
                if re.search(rf"(?<![a-z]){re.escape(name.lower())}(?![a-z])", t)}

    def numbers(t: str) -> set[str]:
        return {fmt(float(n)) for n in re.findall(r"\d+(?:\.\d+)?", t)}

    problems = [f"mentions {g}, not in the doctor's plan" for g in generics(text) - generics(original)]
    times = {"od": "1", "bd": "2", "bid": "2", "tds": "3", "tid": "3", "qds": "4", "qid": "4"}  # written out as "din e 2 bar"
    allowed = numbers(original) | {times[w] for w in re.findall(r"[a-z]+", original.lower()) if w in times}
    problems += [f"number {n} not in the doctor's plan" for n in numbers(text) - allowed]
    problems += [f"drops {g} from the doctor's plan" for g in generics(original) - generics(text)]
    return sorted(problems)
