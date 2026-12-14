"""MBBS doctor actions on AMBER cases: approve, edit and approve, or escalate to RED; and the review fee."""
import re
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, clock
from app.ai.schema import Extraction
from app.applink.client import client
from app.conversation.check import KA_PROMPT, send_red
from app.db.models import Alert, Case, Charge, ReviewAction, User, VillageDoctor
from app.rules import engine

REVIEW_FEE_BDT = "10.00"  # Applink amounts are strings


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
    if edited:
        text = edited_text.strip()  # the doctor's own words are the authority here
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
    start_fee(s, case, vd)
    if not edited:  # an edited reply may change the medicines, so Kemon Achen is not offered for it
        api.send_sms(vd.phone, KA_PROMPT, case_id=case.id)
    return case


def start_fee(s: Session, case: Case, vd: VillageDoctor) -> None:
    """Applink CaaS is two calls: this one only sends the village doctor an OTP; PAY <otp> completes it."""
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


def pay(s: Session, vd: VillageDoctor, text: str) -> None:
    """PAY <otp> from the village doctor: verify against the same reference; never start a second charge."""
    api = client(s)
    charge = s.scalar(select(Charge).where(Charge.phone == vd.phone, Charge.status == "otp_sent")
                      .order_by(Charge.id.desc()))
    m = re.search(r"\b(\d{4,8})\b", text)
    if not charge:
        api.send_sms(vd.phone, "Ashwas: kono fee baki nei.")
    elif not m:
        api.send_sms(vd.phone, "Ashwas: OTP shoho pathan, jemon: PAY 1234")
    elif api.caas_verify(charge.reference, m.group(1), vd.phone):
        if charge.status == "otp_sent":  # the mock settles at once; live waits for the charging notification
            charge.status = "verified"
        audit.log(s, "system", f"review fee OTP accepted ({charge.status})", {"trx": charge.external_trx_id}, charge.case_id)
        api.send_sms(vd.phone, f"Ashwas: Tk {charge.amount[:-3]} fee grohon holo. Dhonnobad.")
    else:
        api.send_sms(vd.phone, "Ashwas: OTP mile nai. Abar pathan: PAY <OTP>")


def settle(s: Session, body: dict) -> None:
    """Applink charging notification: the only thing that marks a charge paid."""
    charge = s.scalar(select(Charge).where(Charge.external_trx_id == str(body.get("externalTrxId", ""))))
    if not charge or charge.status in ("settled", "failed"):
        return  # unknown or already settled: duplicates are expected
    try:
        paid = float(str(body.get("paidAmount", "0")))
    except ValueError:
        paid = 0.0
    ok = body.get("statusCode") == "S1000" and paid >= float(charge.amount)
    charge.status = "settled" if ok else "failed"
    charge.detail = str(body.get("statusDetail", ""))[:200]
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
        if s.scalar(select(Alert.id).where(Alert.case_id == case.id, Alert.level == "OVERDUE")):
            continue
        vd = s.get(VillageDoctor, case.village_doctor_id)
        text = (f"Ashwas {case.code}: daktar review e deri hocche. Shash kosto, khete na para, "
                f"khichuni ba oggan hole opekkha na kore UHC te pathan. Ambulance 999.")
        client(s).send_sms(vd.phone, text, case_id=case.id)
        s.add(Alert(case_id=case.id, level="OVERDUE", to_phone=vd.phone, text=text, created_at=clock.now()))
        audit.log(s, "alert", f"review overdue for case {case.code}", case_id=case.id)
