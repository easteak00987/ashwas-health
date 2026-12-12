"""MBBS doctor actions on AMBER cases: approve, edit and approve, or escalate to RED."""
from sqlalchemy.orm import Session

from app import audit
from app.ai.schema import Extraction
from app.applink.client import client
from app.conversation.check import KA_PROMPT, send_red
from app.db.models import Case, Doctor, ReviewAction, VillageDoctor
from app.rules import engine

REVIEW_FEE_BDT = 10


class ReviewError(ValueError):
    pass


def _load(s: Session, case_id: int, doctor_id: int) -> tuple[Case, Doctor, VillageDoctor]:
    case, doctor = s.get(Case, case_id), s.get(Doctor, doctor_id)
    if not case or not doctor:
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
    api.caas_charge(vd.phone, REVIEW_FEE_BDT, f"review {case.code}")
    api.send_sms(vd.phone, KA_PROMPT, case_id=case.id)
    return case


def escalate(s: Session, case_id: int, doctor_id: int) -> Case:
    case, doctor, vd = _load(s, case_id, doctor_id)
    s.add(ReviewAction(case_id=case.id, doctor_id=doctor.id, action="escalate"))
    audit.log(s, "doctor", f"escalated to RED by {doctor.name} (BMDC {doctor.bmdc})", {"bmdc": doctor.bmdc},
              case.id, actor=doctor.name)
    x = Extraction.model_validate(case.extraction or {})
    send_red(s, case, vd, engine.Result("RED", [], [], ["Escalated by doctor"]), x)
    return case
