"""MBBS doctor actions on AMBER cases: approve, edit and approve, or escalate to RED; and the review fee."""
import re
import secrets
from decimal import Decimal, InvalidOperation
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, clock, config
from app.ai.schema import Extraction
from app.applink.client import client
from app.conversation.check import KA_PROMPT, send_red
from app.db.models import Alert, Case, CaseMessage, Charge, ReviewAction, RuleHitRow, User, VillageDoctor
from app.review.learning import lesson
from app.rules import engine

REVIEW_FEE_BDT = "10.00"  # Applink amounts are strings; the village doctor pays it per doctor-reviewed case
DOCTOR_SHARE_BDT = 7  # of each paid fee, owed to the reviewing doctor; the platform keeps the rest


class ReviewError(ValueError):
    pass


def _load(s: Session, case_id: int, doctor_id: int) -> tuple[Case, User, VillageDoctor]:
    case, doctor = s.get(Case, case_id), s.get(User, doctor_id)
    if not case or not doctor or doctor.role != "doctor" or doctor.status != "approved":
        raise ReviewError("case or doctor not found")
    if case.status != "amber_pending":
        raise ReviewError(f"case is {case.status}, not waiting for review")
    return case, doctor, s.get(VillageDoctor, case.village_doctor_id)


def approve(s: Session, case_id: int, doctor_id: int, edited_text: str | None = None) -> Case:
    case, doctor, vd = _load(s, case_id, doctor_id)
    short = doctor.name.split(" (")[0]
    edited = bool(edited_text and edited_text.strip() and edited_text.strip() != case.draft_reply.strip())
    if edited:  # the doctor's own plan is the authority; the AI only words it, and the checker holds it to the doctor's text
        from app.ai.writer import doctor_plan

        text, info = doctor_plan(case.code, short, edited_text)
        if len(text) > 459:  # three SMS at most
            raise ReviewError(f"The plan is {len(text) - 459} characters too long for 3 SMS. Please shorten it.")
        audit.log(s, "llm", f"doctor's plan worded by {info.source}", {"model": info.model, "prompt": info.prompt_version,
                  "latency_ms": info.latency_ms, "rejected": info.rejected, "doctor_text": edited_text.strip()}, case.id)
    else:
        text = case.draft_reply.replace(f"{case.code}: AMBER.", f"{case.code}: {short} approve korechen.", 1)
        if text == case.draft_reply:
            text = f"{short} approve korechen. {text}"
    case.final_reply, case.status = text, "approved"
    s.add(ReviewAction(case_id=case.id, doctor_id=doctor.id, action="edit" if edited else "approve", reply_text=text))
    audit.log(s, "doctor", f"{'edited and approved' if edited else 'approved'} by {doctor.name} (BMDC {doctor.bmdc})",
              {"bmdc": doctor.bmdc, "edited": edited}, case.id, actor=doctor.name)
    api = client(s)
    api.send_sms(vd.phone, text, case_id=case.id)
    # the lesson repeats the rules' correction, so it goes only when the doctor approved that correction
    if not edited and (line := lesson(set(s.scalars(select(RuleHitRow.rule_id).where(RuleHitRow.case_id == case.id))))):
        api.send_sms(vd.phone, f"Ashwas {case.code} shikkha: {line}", case_id=case.id)
    start_fee(s, case, vd)
    if not edited:  # an edited reply may change the medicines, so Kemon Achen is not offered for it
        api.send_sms(vd.phone, KA_PROMPT, case_id=case.id)
    return case


def ask(s: Session, case_id: int, doctor_id: int, question: str) -> Case:
    """The doctor asks the village doctor before deciding. Asking takes the case: other doctors stop seeing it."""
    case, doctor, vd = _load(s, case_id, doctor_id)
    short = doctor.name.split(" (")[0]
    text = f"Ashwas {case.code}: {short} jante chan: {question.strip()} Uttor: {case.code} <apnar uttor>"
    s.add(ReviewAction(case_id=case.id, doctor_id=doctor.id, action="ask", reply_text=question.strip()))
    audit.log(s, "doctor", f"question to the village doctor by {doctor.name} (BMDC {doctor.bmdc})", {"bmdc": doctor.bmdc}, case.id, actor=doctor.name)
    client(s).send_sms(vd.phone, text, case_id=case.id)
    return case


def answer(s: Session, vd: VillageDoctor, text: str) -> bool:
    """`<CODE> <answer>` from the village doctor: true if it answered a doctor's open question."""
    code, _, rest = text.strip().partition(" ")
    case = s.scalar(select(Case).where(Case.code == code.upper(), Case.village_doctor_id == vd.id, Case.status == "amber_pending"))
    if not case or not rest.strip() or not s.scalar(select(ReviewAction.id).where(ReviewAction.case_id == case.id, ReviewAction.action == "ask")):
        return False
    s.add(CaseMessage(case_id=case.id, direction="in", text=rest.strip()))
    case.updated_at = clock.now()  # the dashboard sees the case changed and shows the answer
    audit.log(s, "sms_in", f"village doctor answered the doctor on {case.code}", None, case.id, actor=vd.name)
    client(s).send_sms(vd.phone, f"Ashwas {case.code}: uttor doctor ke pathano holo. Doctor er siddhanto SMS e asbe.", case_id=case.id)
    return True


def start_fee(s: Session, case: Case, vd: VillageDoctor) -> None:
    """Applink CaaS is two calls: this one only sends the village doctor an OTP; PAY <otp> completes it."""
    if config.APPLINK_TESTING:
        return
    charge = Charge(case_id=case.id, phone=vd.phone, amount=REVIEW_FEE_BDT,
                    external_trx_id=f"ASH{case.code}{secrets.token_hex(8).upper()}")
    s.add(charge)
    s.flush()  # the transaction id is stored before Applink is called, so it is never regenerated
    api = client(s)
    charge.reference = api.caas_start(vd.phone, REVIEW_FEE_BDT, charge.external_trx_id)
    if not charge.reference:
        charge.status = "failed"
        audit.log(s, "system", f"review fee could not start for case {case.code}", {"trx": charge.external_trx_id}, case.id)
        return
    charge.status = "otp_sent"
    api.send_sms(vd.phone, f"Ashwas: doctor review fee Tk {REVIEW_FEE_BDT[:-3]}. OTP elo; pay korte reply: PAY <OTP>",
                 case_id=case.id)


def pay(s: Session, vd: VillageDoctor, text: str, case_id: int | None = None) -> None:
    """PAY <otp> from the village doctor: verify against the same reference; never start a second charge.
    By SMS it pays the latest open fee; the web app names the case."""
    api = client(s)
    q = select(Charge).where(Charge.phone == vd.phone, Charge.status == "otp_sent").with_for_update()
    charge = s.scalar((q.where(Charge.case_id == case_id) if case_id else q).order_by(Charge.id.desc()))
    m = re.search(r"\b(\d{4,8})\b", text)
    if not charge:
        api.send_sms(vd.phone, "Ashwas: kono fee baki nei.")
    elif not m:
        api.send_sms(vd.phone, "Ashwas: OTP shoho pathan, jemon: PAY 1234")
    elif api.caas_verify(charge.reference, m.group(1), vd.phone):
        if charge.status == "otp_sent":  # the mock settles at once; live waits for the charging notification
            charge.status = "verified"
        audit.log(s, "system", f"review fee OTP accepted ({charge.status})", {"trx": charge.external_trx_id}, charge.case_id)
        message = (f"Ashwas: Tk {charge.amount[:-3]} fee grohon holo. Dhonnobad." if charge.status == "settled"
                   else "Ashwas: OTP verified. Payment confirmation pending.")
        api.send_sms(vd.phone, message, case_id=charge.case_id)
    else:
        api.send_sms(vd.phone, "Ashwas: OTP mile nai. Abar pathan: PAY <OTP>", case_id=charge.case_id)


def settle(s: Session, body: dict) -> None:
    """Applink charging notification: the only thing that marks a charge paid."""
    charge = s.scalar(select(Charge).where(Charge.external_trx_id == str(body.get("externalTrxId", ""))).with_for_update())
    if not charge or charge.status in ("settled", "failed"):
        return  # unknown or already settled: duplicates are expected
    code = str(body.get("statusCode") or "")
    if code != "S1000" and not re.fullmatch(r"E[0-9]{4}", code):
        return  # pending or malformed callbacks cannot settle a transaction
    try:
        paid = Decimal(str(body.get("paidAmount", "0")))
    except InvalidOperation:
        paid = Decimal(0)
    ok = (code == "S1000" and paid.is_finite() and paid == Decimal(charge.amount)
          and str(body.get("currency", body.get("Currency", "BDT"))).upper() == "BDT")
    charge.status = "settled" if ok else "failed"
    charge.detail = code
    s.flush()
    message = (f"Ashwas: Tk {charge.amount[:-3]} fee grohon holo. Dhonnobad." if ok
               else "Ashwas: Payment not confirmed. Please check your balance before trying again.")
    client(s).send_sms(charge.phone, message, case_id=charge.case_id)
    charge.internal_trx_id = str(body.get("internalTrxId", ""))[:64]
    audit.log(s, "system", f"review fee {charge.status}: {charge.detail}", {"trx": charge.external_trx_id}, charge.case_id)


def escalate(s: Session, case_id: int, doctor_id: int) -> Case:
    case, doctor, vd = _load(s, case_id, doctor_id)
    s.add(ReviewAction(case_id=case.id, doctor_id=doctor.id, action="escalate"))
    audit.log(s, "doctor", f"escalated to RED by {doctor.name} (BMDC {doctor.bmdc})", {"bmdc": doctor.bmdc},
              case.id, actor=doctor.name)
    x = Extraction.model_validate(case.extraction or {})
    send_red(s, case, vd, engine.Result("RED", [], [], ["Escalated by doctor"]), x)
    return case


REVIEW_DUE = timedelta(minutes=30)  # the time the village doctor is told to expect


def remind_overdue(s: Session) -> None:
    """An AMBER case nobody reviewed in 30 minutes: the village doctor is told once, with the danger signs that
    mean refer now, instead of waiting in silence. It stays in the queue; the dashboard shows how long it waited."""
    late = s.scalars(select(Case).where(Case.status == "amber_pending", Case.created_at <= clock.now() - REVIEW_DUE)).all()
    for case in late:
        asked = select(ReviewAction.id).where(ReviewAction.case_id == case.id, ReviewAction.action == "ask")
        if s.scalar(select(Alert.id).where(Alert.case_id == case.id, Alert.level == "OVERDUE")) or s.scalar(asked):
            continue
        vd = s.get(VillageDoctor, case.village_doctor_id)
        text = (f"Ashwas {case.code}: daktar review e deri hocche. Shash kosto, khete na para, "
                f"khichuni ba oggan hole opekkha na kore UHC te pathan. Ambulance 999.")
        client(s).send_sms(vd.phone, text, case_id=case.id)
        s.add(Alert(case_id=case.id, level="OVERDUE", to_phone=vd.phone, text=text, created_at=clock.now()))
        audit.log(s, "alert", f"review overdue for case {case.code}", case_id=case.id)
