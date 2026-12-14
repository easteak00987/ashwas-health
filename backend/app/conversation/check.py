"""Ashwas Check: a village doctor's case SMS -> extract -> clarify -> rules -> verdict -> reply."""
import random
import time
from dataclasses import asdict
from app.ai import fallback, llm, knowledge
import re
import secrets
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, clock, config, signals
from app.ai import writer
from app.ai.extract import extract
from app.ai.schema import Extraction
from app.applink.client import client
from app.db.models import Alert, Case, CaseMessage, ExtractionRow, RuleHitRow, VerdictRow, VillageDoctor
from app.referral.directory import label, nearest
from app.rules import engine
from app.rules.engine import PlanItem

MAX_ROUNDS = 2
QUESTIONS = {
    "age": "Rogir boyosh koto? (jemon: 3 bochor ba 8 mash)",
    "weight_kg": "Shishur ojon koto kg?",
    "resp_rate": "1 minute e shash koto bar? (gune pathan)",
    "bp": "BP koto? (jemon 150/95)",
}
KA_PROMPT = "Kemon Achen chalu korben? Pathan: KA <rogir number> <poribar number>"
REFERRAL_TTL = timedelta(hours=72)
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
PHONE = re.compile(r"\b(01[3-9]\d{8})\b")


def new_code(s: Session) -> str:
    while True:
        code = "".join(random.choices(CODE_LETTERS, k=5))
        if not s.scalar(select(Case.id).where(Case.code == code)):
            return code


def label_answer(field: str, text: str) -> str:
    """Turn a bare reply like '48' into text the extractor reads unambiguously ('nishshash 48')."""
    t = text.strip()
    bare = re.fullmatch(r"\d+(?:\.\d+)?", t)
    if field == "age":
        return f"boyosh {t} bochor" if bare else f"boyosh {t}"
    if field == "weight_kg":
        return f"{t} kg" if bare else t
    if field == "resp_rate":
        return f"nishshash {t}" if bare else t
    if field == "bp":
        return f"BP {t}"
    return t


def extraction_text(case: Case) -> str:
    # Answers go first: the extractor reads the case part before "dibo" (the plan).
    return " , ".join([*case.answers, case.raw_text])


CLARIFY_TIMEOUT = timedelta(hours=2)


def handle_case_message(s: Session, vd: VillageDoctor, text: str) -> Case:
    open_case = s.scalar(select(Case).where(Case.village_doctor_id == vd.id, Case.status == "clarifying")
                         .order_by(Case.id.desc()))
    if open_case and open_case.updated_at < clock.now() - CLARIFY_TIMEOUT:
        # an unanswered question must not swallow the next patient's case as its answer
        open_case.status, open_case.pending_field = "closed", None
        audit.log(s, "system", "patient # case closed: clarifying question never answered", case_id=open_case.id)
        client(s).send_sms(vd.phone, f"Ashwas {open_case.code}: uttor na pawai bondho holo. Ei SMS notun case.",
                           case_id=open_case.id)
        open_case = None
    if open_case and open_case.pending_field:
        open_case.answers = [*open_case.answers, label_answer(open_case.pending_field, text)]
        case = open_case
    else:
        case = Case(code=new_code(s), village_doctor_id=vd.id, raw_text=text, answers=[])
        s.add(case)
        s.flush()
    s.add(CaseMessage(case_id=case.id, direction="in", text=text))
    audit.log(s, "sms_in", f"from {vd.phone}: {text}", case_id=case.id, actor=vd.name)
    if m := PHONE.search(text):
        case.family_phone = m.group(1)
    process(s, case, vd)
    return case


def process(s: Session, case: Case, vd: VillageDoctor) -> None:
    started = time.monotonic()
    x, info = extract(extraction_text(case))
    s.add(ExtractionRow(case_id=case.id, data=x.model_dump(), source=info.source, model=info.model))
    audit.log(s, "llm", f"extraction via {info.source}" + (f" ({info.model}, {info.latency_ms} ms)" if info.model else ""),
              {"source": info.source, "model": info.model, "prompt": info.prompt_version, "latency_ms": info.latency_ms,
               "fallback_used": info.source == "fallback", "errors": info.attempts, "ai_disagrees": info.ai_disagrees},
              case.id)
    case.extraction = x.model_dump()
    result = engine.evaluate_case(x, info.ai_disagrees)
    api = client(s)

    def save(check=None, reply=""):
        offline = fallback.extract(extraction_text(case)).model_dump()
        detail = dict(provider=(info.provider or llm.provider()) if info.source=="llm" else "offline",
                      model=info.model, prompt=info.prompt_version, examples=info.examples,
                      extraction=case.extraction, offline=offline, attempts=info.attempts,
                      disagreement=info.ai_disagrees or any(offline[k]!=case.extraction[k] for k in
                          ("patient","vitals","danger_signs_reported","planned_drugs","symptoms")),
                      fallback=info.source=="fallback" or bool(check and check.rejected),
                      rules=[h.id for h in result.hits], passages=knowledge.evidence(x,result),
                      checker=asdict(check) if check else None, reply=reply,
                      ms=round((time.monotonic()-started)*1000))
        audit.log(s,"decision","Case decision",detail,case.id)

    # Ask one short question when data is missing, unless it is already RED (never delay a referral).
    if x.missing_fields and result.verdict != "RED" and case.clarify_rounds < MAX_ROUNDS:
        field = x.missing_fields[0]
        case.pending_field, case.status = field, "clarifying"
        case.clarify_rounds += 1
        save(reply=QUESTIONS[field])
        api.send_sms(vd.phone, f"Ashwas {case.code}: {QUESTIONS[field]}", case_id=case.id)
        return

    case.pending_field = None
    case.verdict = result.verdict
    case.plan = [vars(i) for i in result.plan]
    case.notes = result.notes
    s.add(VerdictRow(case_id=case.id, verdict=result.verdict, plan=case.plan, notes=result.notes))
    for h in result.hits:
        s.add(RuleHitRow(case_id=case.id, rule_id=h.id, verdict=h.verdict, description=h.description, source=h.source))
    audit.log(s, "rule", f"verdict {result.verdict}: {', '.join(h.id for h in result.hits) or 'no rule fired'}",
              {"hits": [h.id for h in result.hits], "notes": result.notes}, case.id)
    case.ai_summary = writer.doctor_summary(x, result, vd.name)

    if result.verdict == "RED":
        winfo = send_red(s, case, vd, result, x)
    elif result.verdict == "AMBER":
        draft, winfo = writer.write_reply(case.code, result, x)
        case.draft_reply, case.status = draft, "amber_pending"
        log_writer(s, case, winfo)
        api.send_sms(vd.phone, writer.pending_reply(case.code), case_id=case.id)
    else:
        reply, winfo = writer.write_reply(case.code, result, x)
        log_writer(s, case, winfo)
        case.final_reply, case.status = reply, "green"
        api.send_sms(vd.phone, reply, case_id=case.id)
        api.send_sms(vd.phone, KA_PROMPT, case_id=case.id)
    save(winfo, case.final_reply or case.draft_reply)
    signals.notify(s, vd.union)


def send_red(s: Session, case: Case, vd: VillageDoctor, result: engine.Result, x: Extraction) -> writer.WriteInfo:
    facility = nearest(vd.union, vd.upazila)  # None when the place is unknown: the SMS says nearest UHC
    reply, winfo = writer.write_reply(case.code, result, x, facility)
    log_writer(s, case, winfo)
    case.final_reply, case.status, case.verdict = reply, "red", "RED"
    case.facility_id = facility["id"] if facility else None
    case.ref_token = secrets.token_urlsafe(16)  # 128 bits: the hospital's read-only link, never guessable
    case.ref_expires_at = datetime.now() + REFERRAL_TTL
    api = client(s)
    api.send_sms(vd.phone, reply, case_id=case.id)
    api.send_sms(vd.phone, f"Ashwas {case.code}: hospital ke ei link dekhan (72 ghonta): {config.SITE_URL}/r/{case.ref_token}",
                 case_id=case.id)
    # Doctor dashboard and family are alerted at the same moment as the village doctor.
    s.add(Alert(case_id=case.id, level="RED", to_phone="dashboard", text=f"RED case {case.code}: {case.ai_summary[:200]}"))
    if case.family_phone:
        family_text = (f"Ashwas: {vd.name} (gramer daktar) rogike ekhoni hospital e pathacchen: "
                       f"{label(facility)}. Ambulance 999. Ref {case.code}.")
        if api.send_sms(case.family_phone, family_text, case_id=case.id):
            s.add(Alert(case_id=case.id, level="RED", to_phone=case.family_phone, text=family_text))
    audit.log(s, "alert", f"RED referral to {label(facility)}", {"facility": facility and facility["id"],
                                                                   "family": case.family_phone}, case.id)
    return winfo


def log_writer(s: Session, case: Case, winfo: writer.WriteInfo) -> None:
    audit.log(s, "llm", f"reply via {winfo.source}", {"source": winfo.source, "model": winfo.model,
              "prompt": winfo.prompt_version, "latency_ms": winfo.latency_ms, "checker_rejected": winfo.rejected}, case.id)


def plan_items(case: Case) -> list[PlanItem]:
    return [PlanItem(**i) for i in case.plan or []]
