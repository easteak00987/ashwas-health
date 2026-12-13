"""REST API for the web app (doctor dashboard, phone simulator, family view) and Applink webhooks."""
import hmac
import json
from datetime import timedelta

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
from app.db.models import (Alert, AuditLog, Case, CaseMessage, Checkin, Doctor, Facility, FamilyContact, Outbox,
                           Patient, Prescription, ReviewAction, RuleHitRow, Schedule, Subscription, VillageDoctor,
                           Vital)
from app.kemon_achen import service as kemon_achen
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


_seen: set[str] = set()  # shortcut: in-memory dedupe of Applink requestIds; use a table once retries matter across restarts


def _inbound(b: dict) -> bool:
    """Checks an Applink callback. False means a duplicate delivery: acknowledge it and do nothing."""
    if config.APPLINK_MODE == "live" and b.get("applicationId") != config.APPLINK_APP_ID:
        raise HTTPException(403, "unknown applicationId")
    rid = str(b.get("requestId") or "")
    if rid and rid in _seen:
        return False
    if rid:
        _seen.add(rid)
    return True


ACK = {"statusCode": "S1000", "statusDetail": "Success"}


@router.post("/applink/sms/receive")
async def sms_receive(request: Request, s: Session = DB):
    """Applink MO SMS {sourceAddress, message, requestId, ...}. The simulator sends {from, text}."""
    b = await _body(request)
    phone = phone_from(str(b.get("sourceAddress") or b.get("from") or ""))
    text = " ".join(str(b.get("message") or b.get("text") or "").split())  # trim and collapse whitespace
    kw = config.APPLINK_SMS_KEYWORD.strip()
    if kw and text.lower().startswith(kw.lower() + " "):
        text = text[len(kw) + 1:]
    if not phone or not text:
        raise HTTPException(400, "need sourceAddress/from and message/text")
    if _inbound(b):
        handle_sms(s, phone, text)
    return ACK


@router.post("/applink/ussd/receive")
async def ussd_receive(request: Request, s: Session = DB):
    """Applink MO USSD {sessionId, ussdOperation mo-init|mo-cont, sourceAddress, message, requestId}.
    The reply screen goes out through /ussd/send with the same sessionId."""
    b = await _body(request)
    phone = phone_from(str(b.get("sourceAddress") or b.get("from") or ""))
    session_id = str(b.get("sessionId") or "")
    if not phone or not session_id:
        raise HTTPException(400, "need sourceAddress/from and sessionId")
    if _inbound(b):
        kemon_achen.handle_ussd(s, session_id, phone, str(b.get("message") or b.get("text") or ""))
        s.commit()
    return ACK


def _subscription_change(s: Session, b: dict) -> None:
    """Applink subscriber notification. It carries our API key as "password": checked in constant time, never logged."""
    key = str(b.pop("password", ""))
    if config.APPLINK_MODE == "live" and not hmac.compare_digest(key, config.APPLINK_API_KEY or ""):
        raise HTTPException(403, "bad credentials")
    _inbound(b)
    phone, status = phone_from(str(b.get("subscriberId", ""))), str(b.get("status", "")).rstrip(".")
    sub = s.scalar(select(Subscription).where(Subscription.phone == phone))
    if sub:
        sub.status = "active" if status in ("REGISTERED", "TRIAL") else "inactive"
    audit.log(s, "system", f"subscription {status} for {phone}", {"frequency": b.get("frequency")})


def _charge_outcome(s: Session, b: dict) -> None:
    """Applink charging notification: settles a review-fee charge (deduped by externalTrxId + status)."""
    _inbound(b)
    review.settle(s, b)


@router.post("/applink/subscription/notify")
async def subscription_notify(request: Request, s: Session = DB):
    _subscription_change(s, await _body(request))
    s.commit()
    return ACK


@router.post("/applink/caas/charging-notification")
async def charging_notification(request: Request, s: Session = DB):
    _charge_outcome(s, await _body(request))
    s.commit()
    return ACK


@router.post("/applink/notify")
async def applink_notify(request: Request, s: Session = DB):
    """One URL for both notifications, told apart by their published fields, for portals set up with a single URL."""
    b = await _body(request)
    if "externalTrxId" in b:
        _charge_outcome(s, b)
    elif "subscriberId" in b and "status" in b:
        _subscription_change(s, b)
    else:
        raise HTTPException(400, "not an Applink subscription or charging notification")
    s.commit()
    return ACK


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
    if config.APPLINK_MODE == "live":
        raise HTTPException(403, "demo reset is disabled in live mode")
    from app.db.seed import seed

    seed()
    return {"ok": True}


class AdvanceBody(BaseModel):
    hours: float = 24


@router.post("/demo/advance")
def demo_advance(body: AdvanceBody, s: Session = DB):
    """Fast-forward the demo clock and run the reminder job, so a day of Kemon Achen plays in a second."""
    if not config.DEMO_TIME_ACCELERATION:
        raise HTTPException(403, "DEMO_TIME_ACCELERATION is off")
    now = clock.advance(body.hours)
    audit.log(s, "system", f"demo clock advanced {body.hours:g} h to {now:%a %d %b %H:%M}")
    kemon_achen.tick(s)
    return {"now": now.isoformat(timespec="seconds")}


# ---------------------------------------------------------------- Kemon Achen

class SummaryBody(BaseModel):
    patient_phone: str | None = None
    patient_id: int | None = None


@router.post("/kemon/summary")
def kemon_summary(body: SummaryBody, s: Session = DB):
    p = s.get(Patient, body.patient_id) if body.patient_id else s.scalar(select(Patient).where(Patient.phone == body.patient_phone))
    if not p or not p.enrolled:
        raise HTTPException(404, "no enrolled patient")
    text = kemon_achen.send_weekly(s, p)
    s.commit()
    return {"text": text}


def adherence(s: Session, p: Patient, days: int = 7) -> tuple[int, int]:
    now = clock.now()
    sc = s.scalars(select(Schedule).where(Schedule.patient_id == p.id, Schedule.due_at <= now,
                                          Schedule.due_at >= now - timedelta(days=days),
                                          Schedule.status.in_(["sent", "taken", "missed"]))).all()
    return sum(1 for x in sc if x.status == "taken"), len(sc)


@router.get("/kemon/patients")
def kemon_patients(s: Session = DB):
    out = []
    for p in s.scalars(select(Patient).order_by(Patient.id.desc())):
        vd = s.get(VillageDoctor, p.village_doctor_id) if p.village_doctor_id else None
        taken, due = adherence(s, p)
        last = s.scalar(select(Checkin).where(Checkin.patient_id == p.id).order_by(Checkin.id.desc()))
        alerts = s.scalars(select(Alert).where(Alert.patient_id == p.id, Alert.level.in_(["RED", "AMBER"]))
                           .order_by(Alert.id.desc())).all()
        out.append({"id": p.id, "name": p.name, "phone": p.phone, "enrolled": p.enrolled, "age_years": p.age_years,
                    "village_doctor": vd.name if vd else None, "family": [f.phone for f in kemon_achen.family(s, p)],
                    "taken": taken, "due": due,
                    "last_checkin": {"category": last.category, "at": last.created_at.isoformat(timespec="seconds")} if last else None,
                    "last_alert": {"level": alerts[0].level, "text": alerts[0].text, "at": alerts[0].created_at.isoformat(timespec="seconds")} if alerts else None})
    return out


@router.get("/kemon/patients/{patient_id}")
def kemon_patient(patient_id: int, s: Session = DB):
    p = s.get(Patient, patient_id)
    if not p:
        raise HTTPException(404, "no such patient")
    now = clock.now()
    start = (now - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
    scheds = s.scalars(select(Schedule).where(Schedule.patient_id == p.id, Schedule.due_at >= start,
                                              Schedule.due_at < start + timedelta(days=7)).order_by(Schedule.due_at)).all()
    week = []
    for d in range(7):
        day = start + timedelta(days=d)
        doses = [{"at": x.due_at.isoformat(timespec="minutes"), "status": x.status if x.due_at <= now or x.status != "pending" else "upcoming"}
                 for x in scheds if x.due_at.date() == day.date()]
        week.append({"date": day.date().isoformat(), "doses": doses})
    rx = kemon_achen.active_prescription(s, p)
    taken, due = adherence(s, p)
    summary = kemon_achen.latest_summary(s, p)
    iso = lambda d: d.isoformat(timespec="seconds")
    return {
        "patient": {"id": p.id, "name": p.name, "phone": p.phone, "age_years": p.age_years, "enrolled": p.enrolled},
        "family": [{"name": f.name, "phone": f.phone} for f in kemon_achen.family(s, p)],
        "medicines": [kemon_achen.item_label(it) for it in kemon_achen.items_of(s, rx)] if rx else [],
        "adherence": {"taken": taken, "due": due}, "week": week, "now": iso(now),
        "checkins": [{"answer": c.answer, "category": c.category, "at": iso(c.created_at)} for c in
                     s.scalars(select(Checkin).where(Checkin.patient_id == p.id).order_by(Checkin.id.desc()).limit(10))],
        "readings": [{"kind": v.kind, "value1": v.value1, "value2": v.value2, "verdict": v.verdict, "at": iso(v.created_at)} for v in
                     s.scalars(select(Vital).where(Vital.patient_id == p.id).order_by(Vital.id.desc()).limit(10))],
        "alerts": [{"level": a.level, "text": a.text, "to": a.to_phone, "at": iso(a.created_at)} for a in
                   s.scalars(select(Alert).where(Alert.patient_id == p.id, Alert.level.in_(["RED", "AMBER"]))
                             .order_by(Alert.id.desc()).limit(10))],
        "summary": {"text": summary.text, "at": iso(summary.created_at)} if summary else None,
    }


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


@router.get("/signals")
def signals(s: Session = DB):
    """Anonymised symptom counts per week (this week + 4 before) and per union this week. No patient data."""
    today = clock.now().date()
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=4)  # Monday, 4 weeks back
    rows = s.execute(select(Case.created_at, Case.extraction, VillageDoctor.union)
                     .join(VillageDoctor, Case.village_doctor_id == VillageDoctor.id)
                     .where(Case.created_at >= start)).all()
    weeks = [start + timedelta(weeks=i) for i in range(5)]
    counts: dict[str, list[int]] = {}
    unions: dict[str, dict[str, int]] = {}
    for created, extraction, union in rows:
        w = (created.date() - start).days // 7
        if not 0 <= w < 5:  # the demo clock can move; ignore cases outside the 5-week window
            continue
        for name in {sym.get("name") for sym in (extraction or {}).get("symptoms", []) if sym.get("name")}:
            counts.setdefault(name, [0] * 5)[w] += 1
            if w == 4:
                unions.setdefault(name, {})[union or "unknown"] = unions.get(name, {}).get(union or "unknown", 0) + 1
    order = sorted(counts, key=lambda n: (-counts[n][4], -sum(counts[n]), n))
    return {"weeks": [d.isoformat() for d in weeks],
            "symptoms": [{"name": n, "counts": counts[n], "unions": unions.get(n, {})} for n in order]}
