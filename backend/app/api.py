"""REST API for the web app (doctor dashboard, phone simulator, family view) and Applink webhooks."""
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import case as sql_case
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, clock, config
from app.ai import llm
from app.config import DATA_DIR
from app.applink.client import phone_from
from app.conversation.sms import handle_sms
from app.db.models import (AuditLog, Case, CaseMessage, Doctor, Facility, Outbox, ReviewAction, RuleHitRow,
                           VillageDoctor)
from app.db.session import get_db
from app.review import service as review
from app.rules.engine import PlanItem

router = APIRouter()
DB = Depends(get_db)


# ---------------------------------------------------------------- Applink webhooks

async def _body(request: Request) -> dict:
    try:
        return await request.json()
    except Exception:
        return dict(await request.form())


@router.post("/applink/sms/receive")
async def sms_receive(request: Request, s: Session = DB):
    """Applink MO SMS. TODO(applink-docs): confirm field names; the simulator sends {from, text}."""
    b = await _body(request)
    phone = phone_from(str(b.get("sourceAddress") or b.get("from") or ""))
    text = str(b.get("message") or b.get("text") or "")
    if not phone or not text:
        raise HTTPException(400, "need sourceAddress/from and message/text")
    handle_sms(s, phone, text)
    return {"statusCode": "S1000", "statusDetail": "Success"}


@router.post("/applink/notify")
async def applink_notify(request: Request, s: Session = DB):
    """Subscription and charging notifications from Applink: logged for now. TODO(applink-docs)."""
    b = await _body(request)
    audit.log(s, "system", f"applink notification: {str(b)[:200]}", {"body": b})
    s.commit()
    return {"statusCode": "S1000"}


# ---------------------------------------------------------------- status and simulator

@router.get("/status")
def status():
    return {"ai": "live" if llm.available() else "fallback", "ai_provider": llm.provider(), "ai_model": llm.model(),
            "applink": config.APPLINK_MODE, "now": clock.now().isoformat(timespec="seconds"),
            "time_acceleration": config.DEMO_TIME_ACCELERATION}


@router.get("/outbox")
def outbox(phone: str | None = None, after_id: int = 0, s: Session = DB):
    q = select(Outbox).where(Outbox.id > after_id).order_by(Outbox.id)
    if phone:
        q = q.where(Outbox.to == phone)
    return [{"id": o.id, "to": o.to, "text": o.text, "channel": o.channel, "session_id": o.session_id,
             "ussd_op": o.ussd_op, "at": o.created_at.isoformat(timespec="seconds")} for o in s.scalars(q)]


@router.get("/scenarios")
def scenarios():
    return json.loads((DATA_DIR / "scenarios.json").read_text(encoding="utf-8"))


@router.post("/demo/reset")
def demo_reset():
    from app.db.seed import seed

    seed()
    return {"ok": True}


# ---------------------------------------------------------------- doctor dashboard

VERDICT_ORDER = sql_case({"RED": 0, "AMBER": 1, "GREEN": 2}, value=Case.verdict, else_=3)


def case_row(c: Case, vd: VillageDoctor | None) -> dict:
    x = c.extraction or {}
    p = x.get("patient", {})
    return {"id": c.id, "code": c.code, "status": c.status, "verdict": c.verdict, "raw_text": c.raw_text,
            "village_doctor": vd.name if vd else "", "union": vd.union if vd else "",
            "patient": p, "symptoms": [s["name"] for s in x.get("symptoms", [])],
            "danger_signs": x.get("danger_signs_reported", []),
            "created_at": c.created_at.isoformat(timespec="seconds"),
            "updated_at": c.updated_at.isoformat(timespec="seconds")}


@router.get("/cases")
def list_cases(status: str | None = None, s: Session = DB):
    q = select(Case, VillageDoctor).join(VillageDoctor).where(Case.status != "clarifying") \
        .order_by(VERDICT_ORDER, Case.id.desc())
    if status:
        q = q.where(Case.status == status)
    return [case_row(c, vd) for c, vd in s.execute(q)]


@router.get("/cases/{case_id}")
def get_case(case_id: int, s: Session = DB):
    c = s.get(Case, case_id)
    if not c:
        raise HTTPException(404)
    vd = s.get(VillageDoctor, c.village_doctor_id)
    hits = s.scalars(select(RuleHitRow).where(RuleHitRow.case_id == c.id)).all()
    msgs = s.scalars(select(CaseMessage).where(CaseMessage.case_id == c.id).order_by(CaseMessage.id)).all()
    actions = s.execute(select(ReviewAction, Doctor).join(Doctor).where(ReviewAction.case_id == c.id)).all()
    facility = s.get(Facility, c.facility_id) if c.facility_id else None
    return {**case_row(c, vd), "extraction": c.extraction, "plan": c.plan, "notes": c.notes,
            "plan_text": [PlanItem(**i).text() for i in c.plan or []],
            "ai_summary": c.ai_summary, "draft_reply": c.draft_reply, "final_reply": c.final_reply,
            "rule_hits": [{"id": h.rule_id, "verdict": h.verdict, "description": h.description, "source": h.source}
                          for h in hits],
            "messages": [{"direction": m.direction, "text": m.text, "at": m.created_at.isoformat(timespec="seconds")}
                         for m in msgs],
            "review": [{"action": a.action, "doctor": d.name, "bmdc": d.bmdc, "text": a.reply_text,
                        "at": a.created_at.isoformat(timespec="seconds")} for a, d in actions],
            "facility": {"name": facility.name, "phone": facility.phone, "type": facility.type} if facility else None}


class ReviewBody(BaseModel):
    doctor_id: int
    text: str | None = None


@router.post("/cases/{case_id}/approve")
def approve(case_id: int, body: ReviewBody, s: Session = DB):
    try:
        review.approve(s, case_id, body.doctor_id, body.text)
    except review.ReviewError as e:
        raise HTTPException(409, str(e))
    s.commit()
    return get_case(case_id, s)


@router.post("/cases/{case_id}/escalate")
def escalate(case_id: int, body: ReviewBody, s: Session = DB):
    try:
        review.escalate(s, case_id, body.doctor_id)
    except review.ReviewError as e:
        raise HTTPException(409, str(e))
    s.commit()
    return get_case(case_id, s)


@router.get("/doctors")
def doctors(s: Session = DB):
    return [{"id": d.id, "name": d.name, "bmdc": d.bmdc, "is_demo": d.is_demo} for d in s.scalars(select(Doctor))]


@router.get("/audit")
def audit_log(case_id: int | None = None, limit: int = 200, s: Session = DB):
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 1000))
    if case_id:
        q = q.where(AuditLog.case_id == case_id)
    return [{"id": a.id, "kind": a.kind, "actor": a.actor, "summary": a.summary, "detail": a.detail,
             "case_id": a.case_id, "at": a.created_at.isoformat(timespec="seconds")} for a in s.scalars(q)]


@router.get("/r/{code}")
def referral(code: str, s: Session = DB):
    """Read-only referral summary for the receiving hospital."""
    c = s.scalar(select(Case).where(Case.code == code.upper()))
    if not c:
        raise HTTPException(404, "no case with that code")
    full = get_case(c.id, s)
    keep = ("code", "verdict", "status", "patient", "symptoms", "danger_signs", "ai_summary", "village_doctor",
            "union", "facility", "created_at", "rule_hits")
    return {k: full[k] for k in keep}
