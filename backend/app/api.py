"""REST API for the web app (doctor dashboard, phone simulator, family view) and Applink webhooks."""
import hmac
import json
import logging
import re
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import case as sql_case
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.protected import demo_scope
from app.db.models import FollowUp, LangPref
from app import signals as signals_mod
from app import audit, auth, clock, config, privacy
from app.applink.client import allowed_test_number, client
from app.ai import llm
from app.ai.llm import redact
from app.logs import mask
from app.auth import client_ip, require_role
from app.config import DATA_DIR
from app.applink.client import phone_from
from app.conversation import check
from app.conversation.sms import handle_sms
from app.db.models import (Alert, AuditLog, Case, CaseMessage, Charge, Checkin, Consent, FamilyContact, Outbox, Patient, Prescription,
                           ReviewAction, RuleHitRow, Schedule, Subscription, User, UssdSession, VillageDoctor, Vital)
from app.kemon_achen import messages as kemon_messages
from app.kemon_achen import service as kemon_achen
from app.db.session import get_db
from app.referral.directory import facilities
from app.review import learning
from app.review import service as review
from app.rules.engine import PlanItem

log = logging.getLogger("ashwas.api")
router = APIRouter()
demo = APIRouter(prefix="/demo")  # registered only when APP_ENV=sandbox (see main.py)
DB = Depends(get_db)
STAFF = Depends(require_role("doctor", "admin"))
DOCTOR = Depends(require_role("doctor"))
ADMIN = Depends(require_role("admin"))
ANYONE = Depends(require_role("doctor", "admin", "family"))
READER = Depends(require_role("doctor", "admin", "family", "patient"))  # Kemon Achen records; patients see only their own
PATIENT = Depends(require_role("patient"))
VILLAGE = Depends(require_role("village"))


# ---------------------------------------------------------------- Applink webhooks

async def _body(request: Request) -> dict:
    try:
        return await request.json()
    except Exception:
        return dict(await request.form())


def verify_applink(request: Request, b: dict, password: bool = False, app_id: bool = True) -> None:
    """Applink signs nothing, so: source IP allow-list (if configured), our applicationId (MO SMS, USSD and
    subscriber notifications carry it) and, where Applink sends it, our API key as "password". Constant-time
    compares; the values are never logged. The mock (sandbox only) skips this: the phone simulator calls these."""
    if config.APPLINK_OUTBOUND_ONLY:
        raise HTTPException(503, "Incoming carrier callbacks are paused")
    key = str(b.pop("password", ""))
    if config.APPLINK_MODE != "live":
        if not config.SANDBOX:
            raise HTTPException(401, "unauthorized")
        return
    ok = not config.APPLINK_ALLOWED_IPS or client_ip(request) in config.APPLINK_ALLOWED_IPS
    if app_id:
        ok = hmac.compare_digest(str(b.get("applicationId", "")), config.APPLINK_APP_ID) and ok
    if password:
        ok = hmac.compare_digest(key, config.APPLINK_API_KEY) and ok
    if not ok:
        log.warning("applink webhook refused", extra={"path": request.url.path, "ip": client_ip(request)})  # never the body
        raise HTTPException(401, "unauthorized")


def _inbound(s: Session, b: dict, channel: str) -> bool:
    """An atomic claim, committed or rolled back together with the handler."""
    from hashlib import sha256
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    from app.db.models import InboundReceipt

    rid = str(b.get("requestId") or "").strip()
    if not rid:
        if config.APPLINK_MODE == "live" and channel == "sms":
            raise HTTPException(400, "Missing SMS requestId")
        return True
    digest = sha256(f"{config.APPLINK_APP_ID}|{channel}|{rid}".encode()).hexdigest()
    insert = pg_insert if s.get_bind().dialect.name == "postgresql" else sqlite_insert
    claim = insert(InboundReceipt).values(digest=digest).on_conflict_do_nothing()
    return s.scalar(claim.returning(InboundReceipt.digest)) is not None


ACK = {"statusCode": "S1000", "statusDetail": "Success"}


@router.post("/applink/sms/receive")
async def sms_receive(request: Request, s: Session = DB):
    """Applink MO SMS {sourceAddress, message, requestId, ...}. The simulator sends {from, text}."""
    auth.limit(f"sms:{client_ip(request)}", 120, 60)
    b = await _body(request)
    verify_applink(request, b)
    phone = phone_from(str(b.get("sourceAddress") or b.get("from") or ""))
    text = " ".join(str(b.get("message") or b.get("text") or "").split())  # trim and collapse whitespace
    kw = config.APPLINK_SMS_KEYWORD.strip()
    if kw and text.lower().startswith(kw.lower() + " "):
        text = text[len(kw) + 1:]
    if not phone or not text:
        raise HTTPException(400, "need sourceAddress/from and message/text")
    if config.APPLINK_TESTING and not allowed_test_number(phone):
        raise HTTPException(403, "subscriber not enabled for testing")
    if _inbound(s, b, "sms"):
        handle_sms(s, phone, text)
    return ACK


@router.post("/applink/ussd/receive")
async def ussd_receive(request: Request, s: Session = DB):
    """Applink MO USSD {sessionId, ussdOperation mo-init|mo-cont, sourceAddress, message, requestId}.
    The reply screen goes out through /ussd/send with the same sessionId."""
    if config.APPLINK_TESTING:
        raise HTTPException(403, "USSD not enabled for testing")
    auth.limit(f"ussd:{client_ip(request)}", 120, 60)
    b = await _body(request)
    verify_applink(request, b)
    phone = phone_from(str(b.get("sourceAddress") or b.get("from") or ""))
    session_id = str(b.get("sessionId") or "")
    if not phone or not session_id:
        raise HTTPException(400, "need sourceAddress/from and sessionId")
    if _inbound(s, b, "ussd"):
        kemon_achen.handle_ussd(s, session_id, phone, str(b.get("message") or b.get("text") or ""))
        s.commit()
    return ACK


def _subscription_change(s: Session, request: Request, b: dict) -> None:
    """Applink subscriber notification. It carries our API key as "password": checked in constant time, never logged."""
    verify_applink(request, b, password=True)
    if not _inbound(s, b, "subscription"):
        return
    phone, status = phone_from(str(b.get("subscriberId", ""))), str(b.get("status", "")).rstrip(".")
    if config.APPLINK_TESTING and not allowed_test_number(phone):
        raise HTTPException(403, "subscriber not enabled for testing")
    if not phone or not status:
        raise HTTPException(400, "Missing subscriber or status")
    from app.applink.subscriptions import synchronize
    synchronize(s, phone, status)
    audit.log(s, "system", f"subscription {status} for {phone}", {"frequency": b.get("frequency")})


def _charge_outcome(s: Session, request: Request, b: dict) -> None:
    """Applink charging notification: settles a review-fee charge (deduped by externalTrxId + status).
    Its published payload has no applicationId: the IP allow-list and our own externalTrxId guard it."""
    if config.APPLINK_TESTING:
        raise HTTPException(403, "CaaS not enabled for testing")
    verify_applink(request, b, app_id=False)
    review.settle(s, b)


@router.post("/applink/subscription/notify")
async def subscription_notify(request: Request, s: Session = DB):
    _subscription_change(s, request, await _body(request))
    s.commit()
    return ACK


@router.post("/applink/caas/charging-notification")
async def charging_notification(request: Request, s: Session = DB):
    _charge_outcome(s, request, await _body(request))
    s.commit()
    return ACK


@router.post("/applink/notify")
async def applink_notify(request: Request, s: Session = DB):
    """One URL for both notifications, told apart by their published fields, for portals set up with a single URL."""
    b = await _body(request)
    if "externalTrxId" in b:
        _charge_outcome(s, request, b)
    elif "subscriberId" in b and "status" in b:
        _subscription_change(s, request, b)
    else:
        raise HTTPException(400, "not an Applink subscription or charging notification")
    s.commit()
    return ACK


# ---------------------------------------------------------------- status (public, no data)

@router.get("/status")
def status(response: Response, request: Request, s: Session = DB):
    try:
        s.execute(select(User.id).limit(0))
        s.execute(select(LangPref.phone, LangPref.lang).limit(0))
        db = "ok"
    except Exception:
        db, response.status_code = "down", 503
    from app.worker import last_tick
    scheduler = getattr(request.app.state, "reminder_scheduler", None)
    return {"database": db, "database_engine": s.get_bind().dialect.name,
            "embedded_worker_running": bool(scheduler and scheduler.running),
            "callbacks_paused": config.APPLINK_OUTBOUND_ONLY,
            "registration_paused": config.APPLINK_TESTING and not config.APPLINK_FREE_REGISTRATION_CONFIRMED,
            "last_local_reminder_tick": last_tick.isoformat() if last_tick else None,
            "ai": "live" if llm.available() else "fallback", "ai_free": llm.provider() == "gemini" and config.GEMINI_FREE, "ai_provider": llm.provider(), "ai_model": llm.model(),
            "applink": config.APPLINK_MODE, "restricted_testing": config.APPLINK_TESTING, "env": config.APP_ENV, "rules_version": config.RULES_VERSION,
            "rules_signed_off": config.CLINICAL_RULES_SIGNED_OFF, "now": clock.now().isoformat(timespec="seconds"),
            "time_acceleration": config.SANDBOX and config.DEMO_TIME_ACCELERATION}


# ---------------------------------------------------------------- accounts

class PhoneBody(BaseModel):
    phone: str = Field(max_length=20)


class CodeRequest(PhoneBody):
    daily_fee_ack: bool = False
    turnstile: str | None = Field(None, max_length=4096)


class CodeBody(PhoneBody):
    code: str = Field(pattern=r"^\s*\d{4,8}\s*$")  # Applink OTPs are not always 6 digits


class VillageForm(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    union: str = Field(min_length=2, max_length=60)
    upazila: str = Field(min_length=2, max_length=60)


class VillageSignupBody(CodeRequest, VillageForm):
    pass


class VerifyBody(CodeBody):
    village: VillageForm | None = None  # village doctor sign-up: registered only once the code proves the phone


class SignupBody(CodeRequest):
    name: str = Field(min_length=3, max_length=80)
    bmdc: str = Field(min_length=3, max_length=20)


def _code_reply(code: str | None) -> dict:
    # The same answer whether or not the number has an account, so numbers cannot be probed.
    out = {"sent": True}
    if code and config.SANDBOX and config.APPLINK_MODE == "mock":
        out["sandbox_code"] = code  # sandbox only: no SMS leaves the building, so show the code
    return out


def _check_daily_fee(body: CodeRequest):
    if config.APPLINK_TESTING and not body.daily_fee_ack:
        raise HTTPException(409, "Please acknowledge the Tk 1 daily subscription before requesting a code.")


@router.post("/auth/code")
def auth_code(body: CodeRequest, request: Request, s: Session = DB):
    _check_daily_fee(body)
    auth.limit(f"code:{client_ip(request)}", 10, 600)
    auth.check_turnstile(body.turnstile, client_ip(request))
    return _code_reply(auth.send_code(s, auth.normalize_phone(body.phone)))


@router.post("/auth/signup")
def auth_signup(body: SignupBody, request: Request, s: Session = DB):
    """A doctor asks for an account. It stays pending until an admin checks the BMDC number."""
    _check_daily_fee(body)
    auth.limit(f"code:{client_ip(request)}", 10, 600)
    auth.check_turnstile(body.turnstile, client_ip(request))
    phone = auth.normalize_phone(body.phone)
    if config.APPLINK_TESTING and not allowed_test_number(phone):
        raise HTTPException(403, "Only approved SIMs can use live testing. Switch to Demo.")
    if config.APPLINK_TESTING and not config.APPLINK_FREE_REGISTRATION_CONFIRMED:
        raise HTTPException(409, "Registration paused pending fee confirmation. Switch to Demo.")
    bmdc = body.bmdc.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{2,19}", bmdc):
        raise HTTPException(400, "Enter the BMDC registration number as printed on your certificate.")
    if not s.scalar(select(User.id).where(User.phone == phone)):
        s.add(User(role="doctor", name=" ".join(body.name.split()), phone=phone, bmdc=bmdc, status="pending",
                   is_sandbox=config.SANDBOX))
        audit.log(s, "system", "doctor signed up, waiting for approval", {"bmdc": bmdc})
        s.commit()
    return _code_reply(auth.send_code(s, phone))


@router.post("/auth/village-signup")
def auth_village_signup(body: VillageSignupBody, request: Request, s: Session = DB):
    """A village doctor joins from the web app. Nothing is saved until the code proves the phone."""
    _check_daily_fee(body)
    auth.limit(f"code:{client_ip(request)}", 10, 600)
    auth.check_turnstile(body.turnstile, client_ip(request))
    return _code_reply(auth.send_code(s, auth.normalize_phone(body.phone), new_village_doctor=True))


@router.post("/auth/verify")
def auth_verify(body: VerifyBody, request: Request, response: Response, s: Session = DB):
    auth.limit(f"verify:{client_ip(request)}", 20, 600)
    form = body.village and (" ".join(body.village.name.split()), body.village.union.strip(), body.village.upazila.strip())
    user = auth.check_code(s, auth.normalize_phone(body.phone), body.code.strip().translate(auth.BN_DIGITS), form or None)
    if not user:
        raise HTTPException(400, "That code is wrong or has expired. Ask for a new one.")
    auth.start_session(s, user, response, request)
    return auth.me(user)


@router.post("/auth/logout")
def auth_logout(request: Request, response: Response, s: Session = DB):
    auth.end_session(s, request, response)
    return {"ok": True}


@router.get("/auth/me")
def auth_me(user: User | None = Depends(auth.current_user)):
    if not user:
        raise HTTPException(401, "Sign in first.")
    return auth.me(user)


# ---------------------------------------------------------------- admin

@router.get("/admin/doctors")
def admin_doctors(s: Session = DB, _: User = ADMIN):
    """Doctors with their work: reviews decided, questions asked, and the share of paid review fees owed to them."""
    def work(u: User) -> dict:
        done = select(ReviewAction.case_id).where(ReviewAction.doctor_id == u.id, ReviewAction.action.in_(("approve", "edit")))
        paid = s.scalar(select(func.count(Charge.id)).where(Charge.case_id.in_(done), Charge.status.in_(("verified", "settled")))) or 0
        count = lambda *acts: s.scalar(select(func.count(ReviewAction.id)).where(ReviewAction.doctor_id == u.id, ReviewAction.action.in_(acts))) or 0
        return {"reviews": count("approve", "edit", "escalate"), "questions": count("ask"), "paid_reviews": paid,
                "earned_bdt": paid * review.DOCTOR_SHARE_BDT}
    return [{**auth.me(u), "phone": auth.masked(u.phone), "created_at": u.created_at.isoformat(timespec="seconds"), **work(u)}
            for u in s.scalars(select(User).where(User.role == "doctor").order_by(User.id.desc()))]


@router.get("/admin/village-doctors")
def admin_village_doctors(s: Session = DB, _: User = ADMIN):
    rows = []
    for vd in s.scalars(select(VillageDoctor).order_by(VillageDoctor.id.desc())):
        sub = s.scalar(select(Subscription.status).where(Subscription.phone == vd.phone, Subscription.kind == "village_doctor"))
        cases = s.execute(select(Case.verdict, func.count(Case.id)).where(Case.village_doctor_id == vd.id).group_by(Case.verdict)).all()
        last = s.scalar(select(func.max(Case.created_at)).where(Case.village_doctor_id == vd.id))
        rows.append({"id": vd.id, "code": vd.code, "name": vd.name, "phone": auth.masked(vd.phone), "union": vd.union,
                     "upazila": vd.upazila, "subscription": sub or "none", "cases": {v or "open": n for v, n in cases},
                     "last_case": last.isoformat(timespec="minutes") if last else None,
                     "learning": learning.record(s, vd.id)})
    return rows


class DecisionBody(BaseModel):
    approve: bool


@router.post("/admin/doctors/{user_id}")
def admin_decide(user_id: int, body: DecisionBody, s: Session = DB, admin: User = ADMIN):
    u = s.get(User, user_id)
    if not u or u.role != "doctor":
        raise HTTPException(404, "No such doctor.")
    if u.status == "closed":
        raise HTTPException(409, "This account was closed by the doctor.")
    u.status = "approved" if body.approve else "rejected"
    audit.log(s, "system", f"doctor {u.name} (BMDC {u.bmdc}) {u.status}", {"user_id": u.id}, actor=admin.name or "admin")
    notified = client(s).send_sms(u.phone, f"Ashwas: your doctor account is approved. Sign in at {config.SITE_URL}/doctor to review cases."
                       if body.approve else "Ashwas: your doctor account was not approved. Reply to the Ashwas team if this is a mistake.")
    if config.SANDBOX:
        for item in s.new:
            if isinstance(item, Outbox) and item.to == u.phone and u.demo_owner:
                item.demo_owner = u.demo_owner
    s.commit()
    return {**auth.me(u), "phone": auth.masked(u.phone), "sms_accepted": notified}


@router.post("/admin/patients/{patient_id}/delete")
def admin_delete_patient(patient_id: int, s: Session = DB, admin: User = ADMIN):
    """Deletion on request (by phone or letter to the team): the admin checked who is asking."""
    p = s.get(Patient, patient_id)
    if not p:
        raise HTTPException(404, "No such patient.")
    privacy.delete_patient(s, p, by=f"admin {admin.name}")
    s.commit()
    return {"ok": True}


# ---------------------------------------------------------------- the signed-in user's own account

@router.post("/account/delete")
def account_delete(request: Request, response: Response, s: Session = DB, user: User = Depends(require_role("doctor", "family"))):
    """Family: account and alerts gone. Doctor: account closed; name and BMDC stay on cases they reviewed."""
    if user.role == "family":
        privacy.delete_family_account(s, user)
    else:
        privacy.close_doctor(s, user)
    s.commit()
    auth.end_session(s, request, response)
    return {"ok": True}


@router.post("/account/phone/code")
def account_phone_code(body: PhoneBody, request: Request, s: Session = DB, user: User = ANYONE):
    auth.limit(f"code:{client_ip(request)}", 10, 600)
    phone = auth.normalize_phone(body.phone)
    if phone == user.phone or s.scalar(select(User.id).where(User.phone == phone)):
        raise HTTPException(409, "That number already has an Ashwas account.")
    return _code_reply(auth.send_change_code(s, phone))


@router.post("/account/phone/verify")
def account_phone_verify(body: CodeBody, s: Session = DB, user: User = ANYONE):
    phone = auth.normalize_phone(body.phone)
    if s.scalar(select(User.id).where(User.phone == phone)):
        raise HTTPException(409, "That number already has an Ashwas account.")
    if not auth.consume_code(s, phone, body.code):
        raise HTTPException(400, "That code is wrong or has expired. Ask for a new one.")
    if user.role == "family":  # alerts and summaries follow the new number
        s.execute(update(FamilyContact).where(FamilyContact.phone == user.phone).values(phone=phone))
    audit.log(s, "system", f"{user.role} #{user.id} changed their mobile number", {"user_id": user.id}, actor=user.name or user.role)
    user.phone = phone
    s.commit()
    return auth.me(user)


# ---------------------------------------------------------------- sandbox only (not registered in production)

@demo.get("/outbox")
def outbox(phone: str | None = None, after_id: int = 0, s: Session = DB):
    q = select(Outbox).where(Outbox.id > after_id, Outbox.demo_owner == demo_scope.get()).order_by(Outbox.id)
    if phone:
        q = q.where(Outbox.to == phone)
    return [{"id": o.id, "to": o.to, "text": o.text, "channel": o.channel, "session_id": o.session_id,
             "ussd_op": o.ussd_op, "at": o.created_at.isoformat(timespec="seconds")} for o in s.scalars(q)]


@demo.get("/case-library")
def case_library():
    from app.ai.knowledge import LIBRARY, index
    return [r for r in index(LIBRARY)[0] if r["id"].endswith("-0")]


@demo.get("/scenarios")
def scenarios():
    return json.loads((DATA_DIR / "scenarios.json").read_text(encoding="utf-8"))


@demo.post("/reset")
def demo_reset():
    from app.db.session import engine
    if engine.dialect.name != "sqlite":
        raise HTTPException(403, "Reset is disabled for hosted databases.")
    from app.db.seed import seed

    seed()
    return {"ok": True}


class AdvanceBody(BaseModel):
    hours: float = Field(24, gt=0, le=24 * 14)


@demo.post("/advance")
def demo_advance(body: AdvanceBody, s: Session = DB):
    """Fast-forward the sandbox clock and run the reminder job, so a day of Kemon Achen plays in a second."""
    if not config.DEMO_TIME_ACCELERATION:
        raise HTTPException(403, "DEMO_TIME_ACCELERATION is off")
    now = clock.advance(body.hours)
    audit.log(s, "system", f"sandbox clock advanced {body.hours:g} h to {now:%a %d %b %H:%M}")
    kemon_achen.tick(s)
    return {"now": now.isoformat(timespec="seconds")}


@demo.post("/approve")
def demo_approve(s: Session = DB):
    """The scenario player's "doctor approves" step: the newest case waiting for review, as the first sandbox doctor."""
    case_id = s.scalar(select(Case.id).where(Case.status == "amber_pending", Case.demo_owner == demo_scope.get()).order_by(Case.id.desc()))
    if not case_id:
        raise HTTPException(409, "no case is waiting for review")
    doctor = s.scalar(select(User).where(User.role == "doctor", User.is_sandbox.is_(True), User.status == "approved")
                      .order_by(User.id))
    if not doctor:
        raise HTTPException(409, "no sandbox doctor")
    try:
        review.approve(s, case_id, doctor.id)
    except review.ReviewError as e:
        raise HTTPException(409, str(e))
    s.commit()
    return {"ok": True}


@demo.post("/summary")
def demo_summary(body: PhoneBody, s: Session = DB):
    """The scenario player's "send the weekly summary now" step."""
    p = s.scalar(select(Patient).where(Patient.phone == body.phone, Patient.enrolled.is_(True)))
    if not p:
        raise HTTPException(404, "no enrolled patient")
    text = kemon_achen.send_weekly(s, p)
    s.commit()
    return {"text": text}


# ---------------------------------------------------------------- Kemon Achen

class SummaryBody(BaseModel):
    patient_phone: str | None = None
    patient_id: int | None = None


def visible_patients(s: Session, user: User) -> set[int] | None:
    """Patient ids this user may see: None means all (admin). Patient: their own record. Family: patients whose enrolment lists their number.
    Doctor: patients of cases they reviewed."""
    if user.role == "admin":
        return None
    if user.role == "patient":
        return set(s.scalars(select(Patient.id).where(Patient.phone == user.phone)))
    if user.role == "family":
        return set(s.scalars(select(FamilyContact.patient_id).join(Patient, Patient.id == FamilyContact.patient_id)
                             .where(FamilyContact.phone == user.phone, Patient.enrolled.is_(True))))
    reviewed = select(ReviewAction.case_id).where(ReviewAction.doctor_id == user.id)
    return set(s.scalars(select(Case.patient_id).where(Case.id.in_(reviewed), Case.patient_id.is_not(None))))


def patient_for(s: Session, user: User, patient_id: int | None) -> Patient:
    allowed = visible_patients(s, user)
    p = s.get(Patient, patient_id) if patient_id else None
    if not p or (allowed is not None and p.id not in allowed):
        raise HTTPException(404, "No such patient.")  # 404, not 403: do not confirm the patient exists
    return p


@router.post("/kemon/patients/{patient_id}/stop")
def kemon_stop(patient_id: int, s: Session = DB, user: User = READER):
    p = patient_for(s, user, patient_id)
    if p.enrolled:
        kemon_achen.stop(s, p, user.role)
        client(s).send_sms(p.phone, kemon_messages.say(s, p.phone, "stopped"))
    s.commit()
    return {"ok": True}


@router.post("/kemon/summary")
def kemon_summary(body: SummaryBody, s: Session = DB, user: User = ANYONE):
    pid = body.patient_id or s.scalar(select(Patient.id).where(Patient.phone == body.patient_phone))
    p = patient_for(s, user, pid)
    if not p.enrolled:
        raise HTTPException(404, "No enrolled patient.")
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
def kemon_patients(s: Session = DB, user: User = READER):
    out = []
    allowed = visible_patients(s, user)
    q = select(Patient).order_by(Patient.id.desc())
    if allowed is not None:
        q = q.where(Patient.id.in_(allowed))
    for p in s.scalars(q):
        vd = s.get(VillageDoctor, p.village_doctor_id) if p.village_doctor_id else None
        taken, due = adherence(s, p)
        last = s.scalar(select(Checkin).where(Checkin.patient_id == p.id).order_by(Checkin.id.desc()))
        alerts = s.scalars(select(Alert).where(Alert.patient_id == p.id, Alert.level.in_(["RED", "AMBER"]))
                           .order_by(Alert.id.desc())).all()
        out.append({"id": p.id, "name": p.name, "phone": auth.masked(p.phone), "enrolled": p.enrolled, "age_years": p.age_years,
                    "village_doctor": vd.name if vd else None, "family": [auth.masked(f.phone) for f in kemon_achen.family(s, p)],
                    "taken": taken, "due": due,
                    "last_checkin": {"category": last.category, "at": last.created_at.isoformat(timespec="seconds")} if last else None,
                    "last_alert": {"level": alerts[0].level, "text": alerts[0].text, "at": alerts[0].created_at.isoformat(timespec="seconds")} if alerts else None})
    return out


@router.get("/kemon/patients/{patient_id}")
def kemon_patient(patient_id: int, s: Session = DB, user: User = READER):
    p = patient_for(s, user, patient_id)
    audit.log(s, "access", "Patient record opened", {"user_id": user.id, "patient_id": p.id},
              actor=f"{user.role} #{user.id}")
    s.commit()
    now = clock.now()
    start = (now - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
    scheds = s.scalars(select(Schedule).where(Schedule.patient_id == p.id, Schedule.due_at >= start,
                                              Schedule.due_at < start + timedelta(days=7)).order_by(Schedule.due_at)).all()
    week = []
    for d in range(7):
        day = start + timedelta(days=d)
        doses = [{"id": x.id, "at": x.due_at.isoformat(timespec="minutes"), "status": x.status if x.due_at <= now or x.status != "pending" else "upcoming"}
                 for x in scheds if x.due_at.date() == day.date()]
        week.append({"date": day.date().isoformat(), "doses": doses})
    rx = kemon_achen.active_prescription(s, p)
    taken, due = adherence(s, p)
    summary = kemon_achen.latest_summary(s, p)
    iso = lambda d: d.isoformat(timespec="seconds")
    return {
        "patient": {"id": p.id, "name": p.name, "phone": auth.masked(p.phone), "age_years": p.age_years, "enrolled": p.enrolled},
        "family": [{"name": f.name, "phone": auth.masked(f.phone)} for f in kemon_achen.family(s, p)],
        "medicines": [kemon_achen.item_label(it) for it in kemon_achen.items_of(s, rx)] if rx else [],
        "adherence": {"taken": taken, "due": due}, "week": week, "now": iso(now),
        "checkins": [{"answer": c.answer, "category": c.category, "at": iso(c.created_at)} for c in
                     s.scalars(select(Checkin).where(Checkin.patient_id == p.id).order_by(Checkin.id.desc()).limit(10))],
        "readings": [{"kind": v.kind, "value1": v.value1, "value2": v.value2, "verdict": v.verdict, "at": iso(v.created_at)} for v in
                     s.scalars(select(Vital).where(Vital.patient_id == p.id).order_by(Vital.id.desc()).limit(10))],
        "alerts": [{"level": a.level, "text": a.text, "to": auth.masked(a.to_phone), "at": iso(a.created_at)} for a in
                   s.scalars(select(Alert).where(Alert.patient_id == p.id, Alert.level.in_(["RED", "AMBER"]))
                             .order_by(Alert.id.desc()).limit(10))],
        "summary": {"text": summary.text, "at": iso(summary.created_at)} if summary else None,
    }


# ---------------------------------------------------------------- patient's own web page: the same answers as SMS

class CheckinBody(BaseModel):
    answer: Literal["taken", "fine", "unwell", "1", "2", "3", "4", "5"]  # 1-5: the follow-up question's options
    schedule_id: int | None = None
    lang: Literal["bn", "banglish", "en"] | None = None  # the page's language for the reply


class ReadingBody(BaseModel):
    kind: Literal["bp", "sugar"]
    value1: float = Field(ge=1, le=400)  # systolic mmHg or glucose mmol/L; the rules judge the value
    value2: float | None = Field(default=None, ge=1, le=300)
    lang: Literal["bn", "banglish", "en"] | None = None


def own_patient(s: Session, user: User) -> Patient:
    p = s.scalar(select(Patient).where(Patient.phone == user.phone))
    if not p or not p.enrolled:
        raise HTTPException(409, "Kemon Achen is not active for your number. Your village doctor can start it again.")
    return p


@router.post("/patient/checkin")
def patient_checkin(body: CheckinBody, s: Session = DB, user: User = PATIENT):
    """Web buttons for the SMS replies 3 (taken), 1 (fine), 2 (unwell) and the follow-up options."""
    auth.limit(f"patient:{user.id}", 30, 600)  # answers can text the family and village doctor
    p = own_patient(s, user)
    dose = None
    if body.schedule_id is not None:
        dose = s.scalar(select(Schedule).where(Schedule.id == body.schedule_id, Schedule.patient_id == p.id))
        if not dose or dose.status not in ("sent", "missed", "taken"):
            raise HTTPException(404, "No such reminder.")
    text = {"taken": "3", "fine": "1", "unwell": "2"}.get(body.answer, body.answer)
    reply = kemon_achen.answer(s, p, text, f"sms-{p.phone}", dose, body.lang)  # same state key as SMS: either channel answers a question
    pending = s.get(UssdSession, f"sms-{p.phone}")
    s.commit()
    return {"reply": reply, "question": pending.data.get("menu") if pending and pending.state == "symptom_menu" else None}


@router.post("/patient/reading")
def patient_reading(body: ReadingBody, s: Session = DB, user: User = PATIENT):
    if body.kind == "bp" and (body.value2 is None or body.value2 >= body.value1):
        raise HTTPException(400, "Enter BP as two numbers, the bigger one first, like 140/90.")
    if body.kind == "sugar" and body.value1 > 40:
        raise HTTPException(400, "Enter sugar in mmol/L, like 7.5.")
    auth.limit(f"patient:{user.id}", 30, 600)
    p = own_patient(s, user)
    reply = kemon_achen.record_vital(s, p, body.kind, body.value1, body.value2 if body.kind == "bp" else None, body.lang)
    s.commit()
    return {"reply": reply}


@router.get("/patient/menu/{name}")
def patient_menu(name: str, lang: str = "banglish", _: User = PATIENT):
    if name not in kemon_achen.MENUS:
        raise HTTPException(404)
    if lang in kemon_messages.MENU_WORDS:
        question, words = kemon_messages.MENU_WORDS[lang][name]
        return {"question": question, "options": words}
    question, options = kemon_achen.MENUS[name]
    return {"question": question, "options": [words for words, _cat in options]}


# ---------------------------------------------------------------- doctor dashboard

VERDICT_ORDER = sql_case({"RED": 0, "AMBER": 1, "GREEN": 2}, value=Case.verdict, else_=3)


def case_row(c: Case, vd: VillageDoctor | None) -> dict:
    x = c.extraction or {}
    p = x.get("patient", {})
    return {"id": c.id, "code": c.code, "status": c.status, "verdict": c.verdict, "raw_text": redact(c.raw_text),
            "village_doctor": vd.name if vd else "", "union": vd.union if vd else "",
            "patient": p, "symptoms": [s["name"] for s in x.get("symptoms", [])],
            "danger_signs": x.get("danger_signs_reported", []),
            "created_at": c.created_at.isoformat(timespec="seconds"),
            "updated_at": c.updated_at.isoformat(timespec="seconds")}


@router.get("/cases")
def list_cases(status: str | None = None, s: Session = DB, _: User = STAFF):
    q = select(Case, VillageDoctor).join(VillageDoctor).where(Case.status != "clarifying") \
        .order_by(VERDICT_ORDER, Case.id.desc())
    if _.role == "doctor":
        q = q.where(visible_case(_))
    if status:
        q = q.where(Case.status == status)
    return [case_row(c, vd) for c, vd in s.execute(q)]


def visible_case(user):
    # Shared triage queue. Once reviewed, only the reviewer and admins retain access.
    reviewed = select(ReviewAction.case_id)
    mine = select(ReviewAction.case_id).where(ReviewAction.doctor_id == user.id)
    return Case.id.not_in(reviewed) | Case.id.in_(mine)


@router.get("/cases/{case_id}")
def case_detail(case_id: int, s: Session = DB, _: User = STAFF):
    if _.role == "doctor" and not s.scalar(select(Case.id).where(Case.id == case_id, visible_case(_))):
        raise HTTPException(404)
    data = get_case(case_id, s)
    audit.log(s, "access", "Case opened", {"user_id": _.id}, case_id, actor=f"{_.role} #{_.id}")
    s.commit()
    return data


def get_case(case_id: int, s: Session) -> dict:
    c = s.get(Case, case_id)
    if not c:
        raise HTTPException(404)
    vd = s.get(VillageDoctor, c.village_doctor_id)
    hits = s.scalars(select(RuleHitRow).where(RuleHitRow.case_id == c.id)).all()
    msgs = s.scalars(select(CaseMessage).where(CaseMessage.case_id == c.id).order_by(CaseMessage.id)).all()
    actions = s.execute(select(ReviewAction, User).join(User, User.id == ReviewAction.doctor_id)
                        .where(ReviewAction.case_id == c.id)).all()
    facility = next((f for f in facilities() if f["id"] == c.facility_id), None)  # from the configured list
    return {**case_row(c, vd), "extraction": c.extraction, "plan": c.plan, "notes": c.notes,
            "plan_text": [PlanItem(**i).text() for i in c.plan or []],
            "trace": decision(s, c), "ai_summary": c.ai_summary, "draft_reply": c.draft_reply, "final_reply": c.final_reply,
            "rule_hits": [{"id": h.rule_id, "verdict": h.verdict, "description": h.description, "source": h.source}
                          for h in hits],
            "messages": [{"direction": m.direction, "text": redact(m.text), "at": m.created_at.isoformat(timespec="seconds")}
                         for m in msgs],
            "review": [{"action": a.action, "doctor": d.name, "bmdc": d.bmdc, "text": a.reply_text,
                        "at": a.created_at.isoformat(timespec="seconds")} for a, d in actions],
            "facility": {k: facility[k] for k in ("name", "phone", "type")} if facility else None}


class ReviewBody(BaseModel):
    test: str | None = Field(None, pattern="^(bp|hba1c)$")
    days: int = Field(7, ge=1, le=365)
    text: str | None = Field(None, max_length=480)


@router.post("/cases/{case_id}/approve")
def approve(case_id: int, body: ReviewBody, s: Session = DB, doctor: User = DOCTOR):
    """Only an approved MBBS doctor approves: the action is recorded with their name and BMDC number."""
    try:
        if body.test and body.text and body.text.strip() != get_case(case_id,s)["draft_reply"].strip():
            raise HTTPException(409,"Edited plans cannot start reminders.")
        review.approve(s, case_id, doctor.id, body.text)
        if body.test:
            s.add(FollowUp(case_id=case_id,kind=body.test,due_at=clock.now()+timedelta(days=body.days)))
    except review.ReviewError as e:
        raise HTTPException(409, str(e))
    s.commit()
    return get_case(case_id, s)


class AskBody(BaseModel):
    text: str = Field(min_length=3, max_length=300)


@router.post("/cases/{case_id}/ask")
def ask(case_id: int, body: AskBody, s: Session = DB, doctor: User = DOCTOR):
    try:
        review.ask(s, case_id, doctor.id, body.text)
    except review.ReviewError as e:
        raise HTTPException(409, str(e))
    s.commit()
    return get_case(case_id, s)


# ---------------------------------------------------------------- village doctor web app
# The same functions as the SMS path: a case sent here is checked exactly like one sent by SMS.
# Replies are still sent by SMS too, so the village doctor is told even with the app closed.

def _vd(s: Session, user: User) -> VillageDoctor:
    vd = s.scalar(select(VillageDoctor).where(VillageDoctor.phone == user.phone))
    if not vd:
        raise HTTPException(404, "No village doctor is registered with this number.")
    return vd


def _own_case(s: Session, vd: VillageDoctor, case_id: int) -> Case:
    case = s.get(Case, case_id)
    if not case or case.village_doctor_id != vd.id:
        raise HTTPException(404, "No such case.")
    return case


def _vd_case(s: Session, c: Case) -> dict:
    return _vd_history(s, [c])[0]


def _vd_history(s: Session, cases: list[Case]) -> list[dict]:
    """Batch related rows for the already ownership-filtered page of cases."""
    from collections import defaultdict
    from app.db.models import PrescriptionItem

    if not cases:
        return []
    ids = [case.id for case in cases]
    messages, actions, medicines = defaultdict(list), defaultdict(list), defaultdict(list)
    for msg in s.scalars(select(CaseMessage).where(CaseMessage.case_id.in_(ids)).order_by(CaseMessage.id)):
        messages[msg.case_id].append(msg)
    for action in s.scalars(select(ReviewAction).where(ReviewAction.case_id.in_(ids))):
        actions[action.case_id].append(action)
    charges = {row.case_id: row for row in s.scalars(
        select(Charge).where(Charge.case_id.in_(ids)).order_by(Charge.id))}
    prescriptions = {row.case_id: row for row in s.scalars(
        select(Prescription).where(Prescription.case_id.in_(ids)).order_by(Prescription.id))}
    pending = [rx.id for rx in prescriptions.values() if rx.status == "pending_dispense"]
    if pending:
        for item in s.scalars(select(PrescriptionItem).where(PrescriptionItem.prescription_id.in_(pending))):
            medicines[item.prescription_id].append(item)
    patient_ids = {case.patient_id for case in cases if case.patient_id}
    patients = {row.id: row for row in s.scalars(select(Patient).where(Patient.id.in_(patient_ids)))} if patient_ids else {}
    waiting = set(s.scalars(select(Consent.patient_id).where(
        Consent.patient_id.in_(patient_ids), Consent.status == "pending"))) if patient_ids else set()
    return [_vd_summary(c, messages[c.id], actions[c.id], charges.get(c.id), prescriptions.get(c.id),
                        patients.get(c.patient_id), medicines, waiting) for c in cases]


def _vd_summary(c, msgs, actions, charge, rx, patient, medicines, waiting):
    asked = max((a.created_at for a in actions if a.action == "ask"), default=None)
    answered = asked and any(m.direction == "in" and m.created_at >= asked for m in msgs)
    edited = any(a.action == "edit" for a in actions)
    fee = charge.status if charge else None
    if c.status == "clarifying" and c.pending_field:
        needs = "answer"
    elif c.status == "amber_pending" and asked and not answered:
        needs = "doctor_question"
    elif fee == "otp_sent":
        needs = "pay"
    elif rx and rx.status == "pending_dispense":
        needs = "dispense"
    elif c.status in ("green", "approved") and c.plan and not edited and not c.patient_id:
        needs = "kemon_achen"
    else:
        needs = None
    x = c.extraction or {}
    sandbox_otp = None
    if fee == "otp_sent" and config.SANDBOX and config.APPLINK_MODE == "mock":  # no SMS leaves the sandbox, so show it
        from app.applink.client import _mock_otps

        sandbox_otp = _mock_otps.get(charge.reference or "", ("", None))[1]
    return {"id": c.id, "code": c.code, "status": c.status, "verdict": c.verdict, "needs": needs, "fee": fee,
            "sandbox_otp": sandbox_otp,
            "patient": x.get("patient") or {}, "symptoms": [y["name"] for y in x.get("symptoms", [])],
            "kemon_achen": None if not patient else "waiting" if (
                not patient.enrolled or patient.id in waiting or not rx or rx.status != "active") else "running",
            "medicines": [{"name": it.generic, "label": kemon_achen.item_label(it)}
                          for it in medicines[rx.id]] if needs == "dispense" else [],
            "created_at": c.created_at.isoformat(timespec="seconds"),
            "updated_at": c.updated_at.isoformat(timespec="seconds"),
            "messages": [{"id": m.id, "direction": m.direction, "text": m.text, "at": m.created_at.isoformat(timespec="seconds")}
                         for m in msgs]}


@router.get("/vd/me")
def vd_me(s: Session = DB, user: User = VILLAGE):
    vd = _vd(s, user)
    counts = dict(s.execute(select(Case.verdict, func.count(Case.id)).where(Case.village_doctor_id == vd.id,
                                                                           Case.verdict.is_not(None)).group_by(Case.verdict)).all())
    sub = s.scalar(select(Subscription.status).where(Subscription.phone == vd.phone, Subscription.kind == "village_doctor"))
    return {"name": vd.name, "code": vd.code, "union": vd.union, "upazila": vd.upazila, "subscription": sub or "none",
            "cases": counts, "learning": learning.record(s, vd.id)}


@router.get("/vd/cases")
def vd_cases(s: Session = DB, user: User = VILLAGE):
    vd = _vd(s, user)
    cases = list(s.scalars(select(Case).where(Case.village_doctor_id == vd.id).order_by(Case.id.desc()).limit(50)))
    return _vd_history(s, cases)


class VdText(BaseModel):
    text: str = Field(min_length=2, max_length=480)


class VdNewCase(VdText):
    close_open: bool = False  # the village doctor chose to drop an unanswered question and start a new case


@router.post("/vd/cases")
def vd_new_case(body: VdNewCase, s: Session = DB, user: User = VILLAGE):
    vd = _vd(s, user)
    open_case = s.scalar(select(Case).where(Case.village_doctor_id == vd.id, Case.status == "clarifying"))
    if open_case and not body.close_open:
        raise HTTPException(409, f"Case {open_case.code} is waiting for your answer. Answer it, or start a new case anyway.")
    if open_case:
        open_case.status, open_case.pending_field = "closed", None
        audit.log(s, "system", "patient # case closed: the village doctor started a new case", case_id=open_case.id, actor=vd.name)
    case = check.handle_case_message(s, vd, " ".join(body.text.split()))
    s.commit()
    return _vd_case(s, case)


@router.post("/vd/cases/{case_id}/reply")
def vd_reply(case_id: int, body: VdText, s: Session = DB, user: User = VILLAGE):
    """An answer to Ashwas's clarifying question, or to the MBBS doctor's question."""
    vd = _vd(s, user)
    case = _own_case(s, vd, case_id)
    text = " ".join(body.text.split())
    needs = _vd_case(s, case)["needs"]
    if needs == "answer":
        check.handle_case_message(s, vd, text)  # the open clarifying case is this one: only one is ever open
    elif needs != "doctor_question" or not review.answer(s, vd, f"{case.code} {text}"):
        raise HTTPException(409, "This case is not waiting for an answer.")
    s.commit()
    return _vd_case(s, s.get(Case, case_id))


class VdEnrol(BaseModel):
    patient_phone: str = Field(pattern=r"^\s*01[3-9]\d{8}\s*$")
    family_phone: str = Field(pattern=r"^\s*01[3-9]\d{8}\s*$")
    patient_name: str = Field("", max_length=60)


@router.post("/vd/cases/{case_id}/kemon-achen")
def vd_enrol(case_id: int, body: VdEnrol, s: Session = DB, user: User = VILLAGE):
    vd = _vd(s, user)
    case = _own_case(s, vd, case_id)
    if _vd_case(s, case)["needs"] != "kemon_achen":
        raise HTTPException(409, "Kemon Achen can start only on a final plan that the doctor did not rewrite, once.")
    p, f = body.patient_phone.strip(), body.family_phone.strip()
    if p == f:
        raise HTTPException(400, "The family number must be different from the patient's.")
    started = kemon_achen.start_enrolment(s, vd, f"KA {p} {f} {' '.join(body.patient_name.split())}", case=case)
    s.commit()
    if started is False:
        raise HTTPException(503, "Patient OTP could not be requested. Enrolment has not started.")
    return _vd_case(s, case)


class VdDispense(BaseModel):
    given: list[str] = Field(min_length=1, max_length=20)  # the medicines actually handed over


@router.post("/vd/cases/{case_id}/dispense")
def vd_dispense(case_id: int, body: VdDispense, s: Session = DB, user: User = VILLAGE):
    vd = _vd(s, user)
    case = _own_case(s, vd, case_id)
    rx = s.scalar(select(Prescription).where(Prescription.case_id == case.id, Prescription.status == "pending_dispense")
                  .order_by(Prescription.id.desc()))
    if not rx:
        raise HTTPException(409, "Nothing is waiting to be confirmed on this case.")
    names = {it.generic for it in kemon_achen.items_of(s, rx)}  # DISP matches single words, and brands can have spaces
    given = [g for g in body.given if g in names]
    if not given:
        raise HTTPException(400, "Tick at least one medicine from the list.")
    kemon_achen.confirm_dispense(s, vd, "DISP OK" if set(given) == names else "DISP " + " ".join(given), rx=rx)
    s.commit()
    return _vd_case(s, case)


class VdPay(BaseModel):
    otp: str = Field(pattern=r"^\s*\d{4,8}\s*$")


@router.post("/vd/cases/{case_id}/pay")
def vd_pay(case_id: int, body: VdPay, s: Session = DB, user: User = VILLAGE):
    vd = _vd(s, user)
    case = _own_case(s, vd, case_id)
    if _vd_case(s, case)["fee"] != "otp_sent":
        raise HTTPException(409, "No fee is waiting on this case.")
    review.pay(s, vd, f"PAY {body.otp.strip()}", case_id=case.id)
    s.commit()
    row = _vd_case(s, case)
    if row["fee"] == "otp_sent":
        raise HTTPException(400, "That OTP did not match. Check the Applink SMS and try again.")
    return row


@router.post("/cases/{case_id}/escalate")
def escalate(case_id: int, s: Session = DB, doctor: User = DOCTOR):
    try:
        review.escalate(s, case_id, doctor.id)
    except review.ReviewError as e:
        raise HTTPException(409, str(e))
    s.commit()
    return get_case(case_id, s)


@router.get("/audit")
def audit_log(case_id: int | None = None, limit: int = 200, s: Session = DB, _: User = STAFF):
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 1000))
    if _.role == "doctor":
        q = q.where(AuditLog.case_id.in_(select(Case.id).where(visible_case(_))))
    if case_id:
        q = q.where(AuditLog.case_id == case_id)
    return [{"id": a.id, "kind": a.kind, "actor": a.actor, "summary": mask(a.summary), "case_id": a.case_id, "at": a.created_at.isoformat(timespec="seconds")} for a in s.scalars(q)]


@router.get("/r/{token}")
def referral(token: str, request: Request, s: Session = DB):
    """Read-only referral summary for the receiving hospital: the minimum it needs, no personal phone numbers.
    The token is 128-bit random and expires 72 hours after the referral."""
    auth.limit(f"ref:{client_ip(request)}", 30, 60)
    c = s.scalar(select(Case).where(Case.ref_token == token)) if 16 <= len(token) <= 40 else None
    if not c or not c.ref_expires_at or c.ref_expires_at < datetime.now():
        raise HTTPException(404, "This referral link is not valid or has expired.")
    full = get_case(c.id, s)
    facility = full["facility"] and {k: full["facility"][k] for k in ("name", "type", "phone")}  # a public hospital number
    keep = ("code", "verdict", "status", "patient", "symptoms", "danger_signs", "village_doctor", "union",
            "created_at")
    return {**{k: full[k] for k in keep}, "facility": facility, "ai_summary": redact(full["ai_summary"]),
            "rule_hits": [{k: h[k] for k in ("id", "description", "source")} for h in full["rule_hits"]],
            "expires_at": c.ref_expires_at.isoformat(timespec="minutes")}


@router.get("/signals")
def signals(s: Session = DB, _: User = STAFF):
    """Anonymised symptom counts for the last 5 windows of 7 days and per union, plus outbreak signals
    (app/signals.py). No patient data."""
    return signals_mod.compute(s)


def decision(s, case):
    detail = s.scalar(select(AuditLog.detail).where(AuditLog.kind=="decision",
                      AuditLog.case_id==case.id).order_by(AuditLog.id.desc()).limit(1))
    return {**detail, "code":case.code, "sms":redact(case.raw_text), "verdict":case.verdict or "Pending",
            "reply":case.final_reply or detail["reply"]} if detail else None


@demo.get("/decision/{code}")
def sandbox_trace(code: str, s: Session = DB):
    case = s.scalar(select(Case).where(Case.code==code, Case.demo_owner==demo_scope.get()))
    return decision(s, case) if case else None


@router.get("/admin/activity")
def activity(s: Session = DB, _: User = ADMIN):
    return [data for case in s.scalars(select(Case).order_by(Case.id.desc())) if (data:=decision(s,case))]


def reports(s):
    rows = list(s.scalars(select(AuditLog.detail).where(AuditLog.kind=="evaluation")
                          .order_by(AuditLog.id.desc()).limit(20)))
    snapshot = DATA_DIR / "cases/latest.json"
    if snapshot.exists():
        saved = json.loads(snapshot.read_text(encoding="utf8"))
        if not any(r["at"] == saved["at"] for r in rows):
            rows.append(saved)
    rows.sort(key=lambda r:r["at"], reverse=True)
    for row in rows:
        for run in row["runs"].values():
            run.pop("traces", None)
    return rows


@demo.get("/ai-report")
def sandbox_report(s: Session = DB):
    return reports(s)


@router.get("/admin/ai")
def admin_report(s: Session = DB, _: User = ADMIN):
    return reports(s)


@router.get("/followups")
def followup_queue(s: Session = DB, doctor: User = DOCTOR):
    return [{"code":code,"test":order.kind,"result":order.value}
            for order,code in s.execute(select(FollowUp,Case.code).join(Case,Case.id==FollowUp.case_id)
            .join(ReviewAction,ReviewAction.case_id==Case.id).where(ReviewAction.doctor_id==doctor.id,
            FollowUp.state=="review"))]
