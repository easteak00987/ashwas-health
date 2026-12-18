"""Keep portal notifications and local enrollment consistent. Registering only asks Applink; the user
confirms on their phone (reply A, or Applink's OTP on the website). Any price is set in the portal."""
from sqlalchemy import select
from app import config
from app.applink.client import client
from app.db.models import Subscription


def synchronize(s, phone, status, kind=None):
    # A row lock alone cannot serialize two first-time enrollments.
    if s.get_bind().dialect.name == "postgresql":
        from hashlib import sha256
        from sqlalchemy import text
        key = int.from_bytes(sha256(phone.encode()).digest()[:8], "big", signed=True)
        s.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
    rows = list(s.scalars(select(Subscription).where(Subscription.phone == phone).with_for_update()))
    state = {"REGISTERED": "active", "TRIAL": "active", "UNREGISTERED": "inactive",
             "SUSPENDED": "inactive", "REG_PENDING": "pending", "INITIAL": "pending",
             "PENDING CONFIRMATION": "pending", "INITIAL CHARGING PENDING": "pending",
             }.get(str(status).strip().upper().rstrip("."))
    if not rows:
        rows.append(Subscription(phone=phone, kind=kind or "carrier", status=state or "pending"))
        s.add(rows[0])
    if kind and not any(row.kind == kind for row in rows):
        placeholder = next((r for r in rows if r.kind == "carrier"), None)
        if placeholder:
            placeholder.kind = kind
        else:
            rows.append(Subscription(phone=phone, kind=kind, status=rows[0].status))
            s.add(rows[-1])
    if state:
        for row in rows:
            row.status = state


USABLE = ("REGISTERED", "TRIAL")


def usable(status):
    return str(status).strip().upper().rstrip(".") in USABLE


def enroll(s, phone, kind):
    """Live: a number that is not yet a subscriber is asked to confirm (Applink texts "reply A")."""
    api = client(s)
    status = api.subscription_status(phone) if config.APPLINK_MODE == "live" else "REGISTERED"
    if not usable(status) and (not config.APPLINK_TESTING or config.APPLINK_FREE_REGISTRATION_CONFIRMED):
        status = api.subscribe(phone) or status
    synchronize(s, phone, status, kind)
    return usable(status)
