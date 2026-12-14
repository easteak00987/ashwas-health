"""Reply text, doctor summaries and Kemon Achen texts. The AI may word things; it may not decide them.

Every case reply passes the output checker. If the LLM's text names a drug or number the rule
engine did not allow, the template reply is sent instead.
"""
import re
from dataclasses import dataclass

from app.ai.knowledge import citation
from app.ai import llm
from app.ai.extract import prompt
from app.ai.schema import Extraction
from app.referral import directory
from app.rules.checker import check_reply, check_rewrite
from app.rules.engine import Result, fmt

REASONS = {
    "refer_now": "Bipod chinho",
    "pneumonia_amoxicillin": "Druto shash = pneumonia lokkhon. Guideline: amoxicillin",
    "watch_antibiotic": "Ei antibiotic doctor er onumoti lagbe",
    "antibiotic_check": "Antibiotic er karon sposhto na",
    "new_chronic": "Notun dirgho-meyadi oshudh: doctor confirm korben",
    "dose_issue": "Dose thik kora hoyeche",
    "unknown_drug": "Oshudh chena jayni",
    "duplicate": "Eki oshudh dui bar (eki generic): ekta din",
    "interaction": "Dui oshudh ek sathe jhuki",
    "pregnancy": "Gorbhoboti: doctor dekhben",
    "young_infant": "Khub choto shishu: doctor dekhben",
    "unsure": "Tottho puro bujha jayni: doctor dekhben",
    "needs_doctor": "Doctor ekbar dekhe nishchit korben",
    "not_improving": "Unnoti nei: doctor dekhben",
}


@dataclass
class WriteInfo:
    source: str  # llm | template
    model: str = ""
    prompt_version: str = ""
    latency_ms: int = 0
    rejected: list[str] | None = None  # checker problems with the LLM text
    blocked: bool = False


def reasons(result: Result) -> str:
    keys = list(dict.fromkeys(h.message_key for h in result.hits if h.verdict == result.verdict))
    return ". ".join(REASONS.get(k, "") for k in keys[:2] if REASONS.get(k))


def plan_text(result: Result) -> str:
    return "; ".join(i.text() for i in result.plan)


def template_reply(code: str, result: Result, facility: dict | None = None, doctor: str | None = None) -> str:
    if result.verdict == "RED":
        return f"Ashwas {code}: RED! Ekhoni refer korun: {directory.label(facility)}. Ambulance 999. Oshudher jonno opekkha korben na."
    head = f"Ashwas {code}: {result.verdict}."
    if result.verdict == "GREEN":
        return f"{head} Plan thik ache. {plan_text(result)}. Bipod chinho dekhle refer korun."
    who = f" {doctor} approve korechen." if doctor else ""
    return f"{head}{who} {reasons(result)}. Plan: {plan_text(result)}."


def pending_reply(code: str) -> str:
    return f"Ashwas {code}: AMBER. Doctor dekhchen, 30 min er moddhe uttor dibo. Ei case er reference: {code}."


def extra_numbers(code: str, facility: dict | None) -> set[str]:
    text = f"{code} {(facility or {}).get('phone', '')} 999 30"
    return set(re.findall(r"\d+", text))


def write_reply(code: str, result: Result, x: Extraction, facility: dict | None = None,
                doctor: str | None = None) -> tuple[str, WriteInfo]:
    template = template_reply(code, result, facility, doctor)
    if not llm.available() or result.verdict == "RED":  # RED: fixed wording, fastest possible
        return template, WriteInfo(source="template")
    user = (f"code: {code}\nverdict: {result.verdict}\nreason: {reasons(result)}\n"
            f"approved by: {'DOCTOR' if doctor else '-'}\nPLAN: {plan_text(result) or '(no medicine)'}\n"
            f"guideline: {'; '.join(h.source for h in result.hits[:2]) or '-'}")
    user += "\n" + citation(x, result)
    text, meta = llm.complete_text(prompt("reply_v1.txt"), user)
    info = WriteInfo(source="llm", model=meta.model, prompt_version="reply_v1", latency_ms=meta.latency_ms)
    if text is None:
        info.source, info.rejected = "template", [meta.error]
        return template, info
    text = text.encode("ascii", "ignore").decode()[:320].replace("DOCTOR", doctor or "Doctor")
    problems = check_reply(text, result, x, extra_numbers(code, facility))
    if problems:
        info.blocked = True
        info.source, info.rejected = "template", problems
        return template, info
    return text, info


def doctor_plan(code: str, doctor: str, plan: str) -> tuple[str, WriteInfo]:
    """The MBBS doctor's own plan, worded for the village doctor. If the rewrite changes a medicine
    or a number, the doctor's words are sent as written."""
    head = f"Ashwas {code}: {doctor} er poramorsho: "
    own = head + plan.strip()
    if not llm.available():
        return own, WriteInfo(source="template")
    text, meta = llm.complete_text(prompt("doctor_plan_v1.txt"), f"plan: {plan}")  # no names or codes to the AI
    info = WriteInfo(source="llm", model=meta.model, prompt_version="doctor_plan_v1", latency_ms=meta.latency_ms)
    if text is None:
        info.source, info.rejected = "template", [meta.error]
        return own, info
    text = text.encode("ascii", "ignore").decode().strip()[:459 - len(head)]
    if problems := check_rewrite(plan, text):
        info.blocked, info.source, info.rejected = True, "template", problems
        return own, info
    return head + text, info


def doctor_summary(x: Extraction, result: Result, village_doctor: str = "") -> str:
    """3-5 line English summary for the dashboard."""
    p, v = x.patient, x.vitals
    age = f"{fmt(p.age_years)}y" if p.age_years is not None else f"{fmt(p.age_months)}mo" if p.age_months is not None else "age ?"
    who = " ".join(filter(None, [age, p.sex, f"{fmt(p.weight_kg)} kg" if p.weight_kg else None, "pregnant" if p.pregnant else None]))
    sym = ", ".join(s.name.replace("_", " ") + (f" {fmt(s.duration_days)}d" if s.duration_days else "") for s in x.symptoms) or "none stated"
    vit = ", ".join(filter(None, [
        f"T {fmt(v.temp_f)}F" if v.temp_f else None, f"RR {fmt(v.resp_rate)}/min" if v.resp_rate else None,
        f"BP {fmt(v.bp_sys)}/{fmt(v.bp_dia)}" if v.bp_sys else None, f"SpO2 {fmt(v.spo2)}%" if v.spo2 else None,
        f"glucose {fmt(v.glucose_mmol)} mmol/L" if v.glucose_mmol else None]))
    planned = ", ".join(f"{d.brand or d.raw}" + (f" ({d.generic})" if d.generic and d.brand else "") for d in x.planned_drugs) or "nothing"
    lines = [
        f"{who}. Symptoms: {sym}." + (f" Vitals: {vit}." if vit else ""),
        f"Danger signs: {', '.join(x.danger_signs_reported)}." if x.danger_signs_reported else "No danger signs reported.",
        f"Village doctor{' ' + village_doctor if village_doctor else ''} planned: {planned}.",
        f"Rules: {'; '.join(h.description for h in result.hits) or 'none fired'}.",
    ]
    if x.other_problems:
        lines.append(f"Not covered by the rules: {', '.join(x.other_problems)}.")
    if x.concern:
        lines.append(f"AI concern (for the doctor to judge): {x.concern}")
    if result.plan:
        lines.append(f"Suggested plan: {plan_text(result)}.")
    reference = citation(x, result)
    template = "\n".join(lines)
    # Keep clinical statements deterministic. Only append verified quotations.
    return (template + " " + reference.replace("\n", " ")).strip()


# ---------------------------------------------------------------- Kemon Achen

CHECKIN_WORDS = {
    "taken": ["3", "kheyechi", "khaisi", "kheyesi", "taken", "khelam"],
    "fine": ["1", "bhalo", "valo", "fine", "good", "thik achi"],
    "unwell": ["2", "kharap", "kharap lagche", "bad", "unwell", "osustho"],
    "dizziness": ["matha ghora", "matha ghure", "dizzy"],
    "chest_pain": ["buke betha", "buk betha", "chest pain"],
    "fever": ["jor", "fever"],
    "breathless": ["shash kosto", "shwas kosto", "breathless"],
}
CHECKIN_CATEGORIES = set(CHECKIN_WORDS) | {"other"}


def interpret_checkin(text: str) -> tuple[str, str]:
    """(category, source). Keywords first; the LLM only sees replies the keywords cannot place."""
    t = text.strip().lower()
    for cat in ["chest_pain", "breathless", "dizziness", "fever", "taken", "unwell", "fine"]:
        if any(re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", t) for w in CHECKIN_WORDS[cat]):
            return cat, "keywords"
    if llm.available():
        out, _ = llm.complete_text(prompt("checkin_v1.txt"), text, max_tokens=10)
        word = (out or "").strip().lower().strip(".")
        if word in CHECKIN_CATEGORIES:
            return word, "llm"
    return "other", "keywords"


def weekly_summary(name: str, taken: int, scheduled: int, unwell_days: list[str], readings: list[str],
                   medicines: list[str]) -> tuple[str, str]:
    """(text, source). Template unless an LLM is available and its text passes the drug check."""
    facts = (f"{name} ei soptahe {taken}/{scheduled} bar oshudh kheyechen. "
             + (f"Kharap lagar din: {', '.join(unwell_days)}. " if unwell_days else "Kono din kharap lagar khobor nei. ")
             + (f"Reading: {'; '.join(readings)}. " if readings else ""))
    template = f"Kemon Achen: {facts}Prosno thakle gramer daktarer sathe kotha bolun."
    if not llm.available():
        return template, "template"
    # the AI provider never sees the patient's name: it writes NAME and we put the name back
    anon = facts.replace(name, "NAME") if name else facts
    text, _ = llm.complete_text(prompt("weekly_v1.txt"), f"{anon}\nMedicines: {', '.join(medicines)}", max_tokens=300)
    if not text:
        return template, "template"
    text = text.encode("ascii", "ignore").decode()[:320].replace("NAME", name or "Rogi")
    from app.drugs import db

    allowed = {m.lower() for m in medicines}
    named = {d.generic for d in db.all_drugs() for n in (d.brand, d.generic)
             if re.search(rf"(?<![a-z]){re.escape(n.lower())}(?![a-z])", text.lower())}
    if named - allowed:
        return template, "template"
    return text, "llm"
