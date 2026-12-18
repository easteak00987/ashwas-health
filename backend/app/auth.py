"""Accounts: phone + one-time code by SMS, server-side sessions in an httpOnly cookie, role checks.

Codes are our own and go out as a normal SMS through the Applink client: the mock outbox in the sandbox, the
real network in production. Applink texts only registered numbers, so in live mode a number's first code is
Applink's OTP: entering it registers the number with the app, after which our own codes reach it.
"""
import hashlib
import hmac
import logging
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta

import httpx
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import audit, config
from app.applink.client import client
from app.db.models import AuthSession, FamilyContact, LoginCode, Patient, User, VillageDoctor
from app.db.session import get_db

COOKIE = "ashwas_carrier_session" if config.APPLINK_TESTING else "ashwas_session"
CODE_TTL = timedelta(minutes=5)
MAX_TRIES = 5
APPLINK_OTP = "applink:"  # LoginCode.code_hash of a code Applink sent: this prefix and its referenceNo
MAX_CODES_PER_HOUR = 5
PHONE = re.compile(r"^01[3-9][0-9]{8}$")
BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
log = logging.getLogger("ashwas.auth")


# ---------------------------------------------------------------- rate limits and client address

_hits: dict[str, deque] = defaultdict(deque)  # shortcut: per-process memory; move to Redis when running several API workers


def limit(key: str, n: int, seconds: float) -> None:
    """Allow n calls per `seconds` for key, else 429."""
    now, q = time.monotonic(), _hits[key]
    while q and q[0] <= now - seconds:
        q.popleft()
    if len(q) >= n:
        raise HTTPException(429, "Too many requests. Try again in a few minutes.")
    q.append(now)


def client_ip(request: Request) -> str:
    """The caller's address. X-Forwarded-For is believed only from a configured proxy."""
    peer = request.client.host if request.client else ""
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd and peer in config.TRUSTED_PROXIES:
        # Ignore caller-supplied prefixes. Only peel known proxy hops.
        for hop in reversed(fwd.split(",")):
            if peer not in config.TRUSTED_PROXIES:
                break
            peer = hop.strip()
    return peer


# ---------------------------------------------------------------- codes

def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"[^0-9]", "", (raw or "").translate(BN_DIGITS))  # "০১৭..." is the same number as "017..."
    if digits.startswith("880"):
        digits = digits[2:]
    if not PHONE.match(digits):
        raise HTTPException(400, "Enter a Bangladeshi mobile number, like 01712345678.")
    return digits


def masked(phone: str | None) -> str:
    """017••••0101: enough to recognise a number on screen, not enough to call it."""
    return f"{phone[:3]}••••{phone[-4:]}" if phone and len(phone) >= 8 else "••••"


def check_turnstile(token: str | None, ip: str) -> None:
    """Cloudflare Turnstile, only when TURNSTILE_SECRET_KEY is set."""
    if not config.TURNSTILE_SECRET_KEY:
        return
    try:
        r = httpx.post("https://challenges.cloudflare.com/turnstile/v0/siteverify", timeout=5,
                       data={"secret": config.TURNSTILE_SECRET_KEY, "response": token or "", "remoteip": ip})
        ok = r.json().get("success") is True
    except (httpx.HTTPError, ValueError):
        ok = False
    if not ok:
        raise HTTPException(400, "Please confirm you are not a robot and try again.")


def can_sign_in(s: Session, phone: str) -> bool:
    user = s.scalar(select(User).where(User.phone == phone))
    if user:
        return user.status != "rejected"
    return family_name(s, phone) is not None or village_doctor(s, phone) is not None or patient(s, phone) is not None


def village_doctor(s: Session, phone: str) -> VillageDoctor | None:
    return s.scalar(select(VillageDoctor).where(VillageDoctor.phone == phone))


def patient(s: Session, phone: str) -> Patient | None:
    """The enrolled Kemon Achen patient with this number: they gave consent by OTP, so they may sign in."""
    return s.scalar(select(Patient).where(Patient.phone == phone, Patient.enrolled.is_(True)))


def family_name(s: Session, phone: str) -> str | None:
    """The family contact's name if this number is the family contact of an enrolled patient, else None."""
    row = s.execute(select(FamilyContact.name).join(Patient, Patient.id == FamilyContact.patient_id)
                    .where(FamilyContact.phone == phone, Patient.enrolled.is_(True))).first()
    return None if row is None else (row[0] or "")


def send_code(s: Session, phone: str, new_village_doctor: bool = False) -> str | None:
    """Sends a sign-in code if the number may sign in, or may register as a village doctor.
    Returns the code (the caller decides whether to show it)."""
    if config.APPLINK_TESTING:
        from app.applink.client import allowed_test_number
        if not allowed_test_number(phone):
            raise HTTPException(403, "Only approved SIMs can use live testing. Switch to Demo.")
    hour_ago = datetime.now() - timedelta(hours=1)
    recent = s.scalar(select(func.count()).select_from(LoginCode)
                      .where(LoginCode.phone == phone, LoginCode.created_at >= hour_ago))
    if recent >= MAX_CODES_PER_HOUR:
        raise HTTPException(429, "Too many codes for this number. Try again in an hour.")
    everyone = s.scalar(select(func.count()).select_from(LoginCode).where(LoginCode.created_at >= hour_ago))
    if everyone >= config.OTP_GLOBAL_PER_HOUR:
        log.error("sign-in code global limit hit", extra={"alert": "otp_global_limit", "per_hour": config.OTP_GLOBAL_PER_HOUR})
        raise HTTPException(429, "Sign-in is busy. Try again in a few minutes.")
    if not (can_sign_in(s, phone) or (new_village_doctor and not s.scalar(select(User.id).where(User.phone == phone)))):
        return None
    if needs_registration(s, phone):
        if config.APPLINK_TESTING and not config.APPLINK_FREE_REGISTRATION_CONFIRMED:
            raise HTTPException(409, "New carrier registration is paused until Banglalink confirms the fee. Try Demo.")
        pending = s.scalar(select(LoginCode.id).where(LoginCode.phone == phone, LoginCode.used.is_(False),
                                                      LoginCode.code_hash.startswith(APPLINK_OTP), LoginCode.attempts < MAX_TRIES,
                                                      LoginCode.expires_at > datetime.now()))
        if pending:
            return None  # the code Applink already sent is still valid: never ask Applink for a second one
        gateway = client(s)
        if ref := gateway.request_otp(phone):
            s.add(LoginCode(phone=phone, code_hash=APPLINK_OTP + ref, expires_at=datetime.now() + CODE_TTL))
            s.commit()
            return None  # Applink texts the code itself; we never see it
        # Applink refuses a new code (E8405) while its earlier one is open, which outlasts our 5 minutes.
        # Reopen that earlier code so the SMS the user already has still works; Applink's verify decides.
        earlier = s.scalar(select(LoginCode).where(LoginCode.phone == phone, LoginCode.used.is_(False),
                                                   LoginCode.code_hash.startswith(APPLINK_OTP), LoginCode.attempts < MAX_TRIES,
                                                   LoginCode.created_at > datetime.now() - timedelta(hours=3))
                           .order_by(LoginCode.id.desc()).limit(1))
        if earlier:
            earlier.expires_at = datetime.now() + CODE_TTL
            s.commit()
            return None
        if config.APPLINK_TESTING or new_village_doctor or village_doctor(s, phone):
            s.add(LoginCode(phone=phone, code_hash="otp_failed", expires_at=datetime.now(), used=True))  # rate limit
            s.commit()
            error = getattr(gateway, "otp_error", "")
            raise HTTPException(503, f"Banglalink did not send a new code just now{f' ({error})' if error else ''}. "
                                     "Wait 30 minutes and try again, or join by SMS: send START ashwassms to 21213, "
                                     "reply A, then sign in here.")
    code = f"{secrets.randbelow(10**6):06d}"
    attempt = LoginCode(phone=phone, code_hash=_hash(code), expires_at=datetime.now() + CODE_TTL)
    s.add(attempt)
    if not client(s).send_sms(phone, f"Ashwas sign-in code: {code}. Valid 5 minutes. Never share it."):
        attempt.used = True  # count failed sends against the rate limit
        s.commit()
        return None  # preserve the same public response for unknown accounts
    s.commit()
    return code


def needs_registration(s: Session, phone: str) -> bool:
    """Live mode: Applink will not text this number until it is registered with the app."""
    if config.APPLINK_MODE != "live":
        return False
    from app.applink.subscriptions import usable

    return not usable(client(s).subscription_status(phone))


def consume_code(s: Session, phone: str, code: str) -> bool:
    """True once for the latest unexpired code sent to this phone; at most MAX_TRIES guesses."""
    row = s.scalar(select(LoginCode).where(LoginCode.phone == phone, LoginCode.used.is_(False),
                                           LoginCode.expires_at > datetime.now()).order_by(LoginCode.id.desc()))
    if not row or row.attempts >= MAX_TRIES:
        return False
    row.attempts += 1
    if row.code_hash.startswith(APPLINK_OTP):
        ok = client(s).verify_otp(row.code_hash.removeprefix(APPLINK_OTP), code)
    else:
        ok = hmac.compare_digest(row.code_hash, _hash(code.strip()))
    if not ok:
        s.commit()
        return False
    row.used = True
    return True


def send_change_code(s: Session, phone: str) -> str:
    """A code to confirm a new number for a signed-in user (same per-number and global limits)."""
    hour_ago = datetime.now() - timedelta(hours=1)
    if s.scalar(select(func.count()).select_from(LoginCode).where(LoginCode.phone == phone, LoginCode.created_at >= hour_ago)) >= MAX_CODES_PER_HOUR:
        raise HTTPException(429, "Too many codes for this number. Try again in an hour.")
    if s.scalar(select(func.count()).select_from(LoginCode).where(LoginCode.created_at >= hour_ago)) >= config.OTP_GLOBAL_PER_HOUR:
        log.error("sign-in code global limit hit", extra={"alert": "otp_global_limit", "per_hour": config.OTP_GLOBAL_PER_HOUR})
        raise HTTPException(429, "Sign-in is busy. Try again in a few minutes.")
    code = f"{secrets.randbelow(10**6):06d}"
    attempt = LoginCode(phone=phone, code_hash=_hash(code), expires_at=datetime.now() + CODE_TTL)
    s.add(attempt)
    if not client(s).send_sms(phone, f"Ashwas: code to confirm this as your new number: {code}. Valid 5 minutes."):
        attempt.used = True  # count failed sends against the rate limit
        s.commit()
        raise HTTPException(503, "SMS not confirmed. Please try later.")
    s.commit()
    return code


def check_code(s: Session, phone: str, code: str, register: tuple[str, str, str] | None = None) -> User | None:
    """`register`: (name, union, upazila) from the village doctor sign-up form, used only once the code proves the phone."""
    if not consume_code(s, phone, code):
        return None
    user = s.scalar(select(User).where(User.phone == phone))
    if not user and register and not village_doctor(s, phone):
        from app.conversation.sms import register as register_vd

        register_vd(s, phone, "REG", None, form=register)  # the same registration as the REG SMS
        s.flush()
    if not user and (vd := village_doctor(s, phone)):
        user = User(role="village", name=vd.name, phone=phone, status="approved", is_sandbox=config.SANDBOX)
        s.add(user)
    elif not user and (pt := patient(s, phone)):
        user = User(role="patient", name=pt.name, phone=phone, status="approved", is_sandbox=config.SANDBOX)
        s.add(user)
    elif not user and (name := family_name(s, phone)) is not None:
        user = User(role="family", name=name, phone=phone, status="approved", is_sandbox=config.SANDBOX)
        s.add(user)
    if not user or user.status == "rejected":
        s.commit()
        return None
    s.commit()
    return user


# ---------------------------------------------------------------- sessions

def start_session(s: Session, user: User, response: Response, request: Request | None = None) -> None:
    """A new random session id on every sign-in; any session the browser already had is ended."""
    if request is not None and (old := request.cookies.get(COOKIE)):
        s.execute(delete(AuthSession).where(AuthSession.token_hash == _hash(old)))
    token = secrets.token_urlsafe(32)
    hours = config.SESSION_HOURS
    s.add(AuthSession(token_hash=_hash(token), user_id=user.id, expires_at=datetime.now() + timedelta(hours=hours)))
    s.execute(delete(AuthSession).where(AuthSession.expires_at < datetime.now()))
    audit.log(s, "system", f"{user.role} signed in", {"user_id": user.id}, actor=user.name or user.role)
    s.commit()
    response.set_cookie(COOKIE, token, max_age=int(hours * 3600), httponly=True, secure=True, samesite="lax", path="/")


def end_session(s: Session, request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        s.execute(delete(AuthSession).where(AuthSession.token_hash == _hash(token)))
        s.commit()
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="lax")


def current_user(request: Request, s: Session = Depends(get_db)) -> User | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    return s.scalar(select(User).join(AuthSession, AuthSession.user_id == User.id)
                    .where(AuthSession.token_hash == _hash(token), AuthSession.expires_at > datetime.now()))


def require_role(*roles: str):
    """Dependency: a signed-in user with one of these roles. Doctors must also be approved by an admin."""
    def check(user: User | None = Depends(current_user)) -> User:
        if not user:
            raise HTTPException(401, "Sign in first.")
        if user.role not in roles or user.status != "approved":
            raise HTTPException(403, "You do not have access to this.")
        return user
    return check


def me(user: User) -> dict:
    return {"id": user.id, "role": user.role, "name": user.name, "phone": user.phone, "bmdc": user.bmdc,
            "status": user.status}
