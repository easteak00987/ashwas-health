"""SQLite tables (SQLAlchemy 2). Postgres-ready: only portable column types are used."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.clock import now
from app.db.protected import Protected, demo_scope


class Base(DeclarativeBase):
    pass


def pk():
    return mapped_column(Integer, primary_key=True)


def created():
    return mapped_column(DateTime, default=now)


def fk(table: str, nullable=True):
    return mapped_column(ForeignKey(f"{table}.id"), nullable=nullable)


class VillageDoctor(Base):
    __tablename__ = "village_doctors"
    id: Mapped[int] = pk()
    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(Protected("VillageDoctor.name"))
    phone: Mapped[str] = mapped_column(Protected("VillageDoctor.phone", searchable=True), unique=True)
    union: Mapped[str] = mapped_column(String(80), default="")
    upazila: Mapped[str] = mapped_column(String(80), default="", server_default="")
    created_at: Mapped[datetime] = created()


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[int] = pk()
    name: Mapped[str] = mapped_column(Protected("Patient.name"), default="")
    phone: Mapped[str] = mapped_column(Protected("Patient.phone", searchable=True), unique=True)
    age_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    sex: Mapped[str | None] = mapped_column(String(1), nullable=True)
    village_doctor_id: Mapped[int | None] = fk("village_doctors")
    enrolled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = created()


class FamilyContact(Base):
    __tablename__ = "family_contacts"
    id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk("patients", nullable=False)
    name: Mapped[str] = mapped_column(Protected("FamilyContact.name"), default="")
    phone: Mapped[str] = mapped_column(Protected("FamilyContact.phone", searchable=True))
    relation: Mapped[str] = mapped_column(String(32), default="family")


class User(Base):
    """An account for the web app. Doctors are MBBS reviewers; family users see only their own relatives."""
    __tablename__ = "users"
    demo_owner: Mapped[str | None] = mapped_column(String(64), nullable=True, default=lambda: demo_scope.get())
    id: Mapped[int] = pk()
    role: Mapped[str] = mapped_column(String(10))  # admin | doctor | family | village (village doctor)
    name: Mapped[str] = mapped_column(Protected("User.name"), default="")
    phone: Mapped[str] = mapped_column(Protected("User.phone", searchable=True), unique=True)
    bmdc: Mapped[str] = mapped_column(String(32), default="")
    status: Mapped[str] = mapped_column(String(10), default="approved")  # pending | approved | rejected
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class AuthSession(Base):
    """Server-side session. Only the SHA-256 of the cookie value is stored."""
    __tablename__ = "auth_sessions"
    id: Mapped[int] = pk()
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[int] = fk("users", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class LoginCode(Base):
    """One-time sign-in code sent by SMS. Stored hashed; at most 5 tries."""
    __tablename__ = "login_codes"
    id: Mapped[int] = pk()
    phone: Mapped[str] = mapped_column(Protected("LoginCode.phone", searchable=True), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Case(Base):
    __tablename__ = "cases"
    demo_owner: Mapped[str | None] = mapped_column(String(64), nullable=True, default=lambda: demo_scope.get())
    id: Mapped[int] = pk()
    code: Mapped[str] = mapped_column(String(12), unique=True)  # referral code, /r/<code>
    village_doctor_id: Mapped[int] = fk("village_doctors", nullable=False)
    patient_id: Mapped[int | None] = fk("patients")
    # clarifying | green | amber_pending | approved | red | closed
    status: Mapped[str] = mapped_column(String(20), default="clarifying")
    verdict: Mapped[str | None] = mapped_column(String(8), nullable=True)
    raw_text: Mapped[str] = mapped_column(Protected("Case.raw_text"), default="")
    clarify_rounds: Mapped[int] = mapped_column(Integer, default=0)
    pending_field: Mapped[str | None] = mapped_column(String(16), nullable=True)  # the question we asked
    answers: Mapped[list] = mapped_column(Protected("Case.answers", structured=True), default=list)  # labelled answers to clarifying questions
    family_phone: Mapped[str | None] = mapped_column(Protected("Case.family_phone", searchable=True), nullable=True)  # number found in the message
    extraction: Mapped[dict | None] = mapped_column(Protected("Case.extraction", structured=True), nullable=True)
    plan: Mapped[list | None] = mapped_column(Protected("Case.plan", structured=True), nullable=True)  # allowed plan items
    notes: Mapped[list | None] = mapped_column(Protected("Case.notes", structured=True), nullable=True)
    ai_summary: Mapped[str] = mapped_column(Protected("Case.ai_summary"), default="")
    draft_reply: Mapped[str] = mapped_column(Protected("Case.draft_reply"), default="")
    final_reply: Mapped[str] = mapped_column(Protected("Case.final_reply"), default="")
    facility_id: Mapped[str | None] = mapped_column(String(16), nullable=True)
    ref_token: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)  # /r/<token> for the hospital
    ref_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class FollowUp(Base):
    __tablename__ = "followups"
    id: Mapped[int] = pk()
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), unique=True)
    kind: Mapped[str] = mapped_column(String(10))
    due_at: Mapped[datetime] = mapped_column(DateTime)
    state: Mapped[str] = mapped_column(String(10), default="pending")
    value: Mapped[str] = mapped_column(Protected("FollowUp.value"), default="")


class CaseMessage(Base):
    __tablename__ = "case_messages"
    id: Mapped[int] = pk()
    case_id: Mapped[int] = fk("cases", nullable=False)
    direction: Mapped[str] = mapped_column(String(3))  # in | out
    text: Mapped[str] = mapped_column(Protected("CaseMessage.text"))
    created_at: Mapped[datetime] = created()


class ExtractionRow(Base):
    __tablename__ = "extractions"
    id: Mapped[int] = pk()
    case_id: Mapped[int] = fk("cases", nullable=False)
    data: Mapped[dict] = mapped_column(Protected("ExtractionRow.data", structured=True))
    source: Mapped[str] = mapped_column(String(16))  # llm | fallback
    model: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = created()


class VerdictRow(Base):
    __tablename__ = "verdicts"
    id: Mapped[int] = pk()
    case_id: Mapped[int] = fk("cases", nullable=False)
    verdict: Mapped[str] = mapped_column(String(8))
    plan: Mapped[list] = mapped_column(Protected("VerdictRow.plan", structured=True), default=list)
    notes: Mapped[list] = mapped_column(Protected("VerdictRow.notes", structured=True), default=list)
    created_at: Mapped[datetime] = created()


class RuleHitRow(Base):
    __tablename__ = "rule_hits"
    id: Mapped[int] = pk()
    case_id: Mapped[int | None] = fk("cases")
    patient_id: Mapped[int | None] = fk("patients")
    rule_id: Mapped[str] = mapped_column(String(64))
    verdict: Mapped[str] = mapped_column(String(8))
    description: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created()


class ReviewAction(Base):
    __tablename__ = "review_actions"
    id: Mapped[int] = pk()
    case_id: Mapped[int] = fk("cases", nullable=False)
    doctor_id: Mapped[int] = fk("users", nullable=False)
    action: Mapped[str] = mapped_column(String(16))  # approve | edit | escalate
    reply_text: Mapped[str] = mapped_column(Protected("ReviewAction.reply_text"), default="")
    created_at: Mapped[datetime] = created()


class Prescription(Base):
    __tablename__ = "prescriptions"
    id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk("patients", nullable=False)
    case_id: Mapped[int | None] = fk("cases")
    status: Mapped[str] = mapped_column(String(20), default="pending_dispense")  # pending_dispense | active | ended
    created_at: Mapped[datetime] = created()


class PrescriptionItem(Base):
    __tablename__ = "prescription_items"
    id: Mapped[int] = pk()
    prescription_id: Mapped[int] = fk("prescriptions", nullable=False)
    generic: Mapped[str] = mapped_column(Protected("PrescriptionItem.generic"))
    brand: Mapped[str | None] = mapped_column(Protected("PrescriptionItem.brand"), nullable=True)
    dose_text: Mapped[str] = mapped_column(Protected("PrescriptionItem.dose_text"))
    times_per_day: Mapped[float] = mapped_column(Float, default=1)
    days: Mapped[float] = mapped_column(Float, default=1)


class Schedule(Base):
    __tablename__ = "schedules"
    id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk("patients", nullable=False)
    item_id: Mapped[int] = fk("prescription_items", nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | sent | taken | missed
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Checkin(Base):
    __tablename__ = "checkins"
    id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk("patients", nullable=False)
    schedule_id: Mapped[int | None] = fk("schedules")
    answer: Mapped[str] = mapped_column(Protected("Checkin.answer"))
    category: Mapped[str] = mapped_column(String(24))  # taken | fine | unwell | symptom:<name> | other
    created_at: Mapped[datetime] = created()


class Vital(Base):
    __tablename__ = "vitals"
    id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk("patients", nullable=False)
    kind: Mapped[str] = mapped_column(String(8))  # bp | sugar | spo2 | temp
    value1: Mapped[float] = mapped_column(Protected("Vital.value1", structured=True))
    value2: Mapped[float | None] = mapped_column(Protected("Vital.value2", structured=True), nullable=True)
    verdict: Mapped[str] = mapped_column(String(8), default="GREEN")
    created_at: Mapped[datetime] = created()


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = pk()
    patient_id: Mapped[int | None] = fk("patients")
    case_id: Mapped[int | None] = fk("cases")
    level: Mapped[str] = mapped_column(String(8))
    to_phone: Mapped[str] = mapped_column(Protected("Alert.to_phone", searchable=True))
    text: Mapped[str] = mapped_column(Protected("Alert.text"))
    created_at: Mapped[datetime] = created()


class Consent(Base):
    __tablename__ = "consents"
    id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk("patients", nullable=False)
    otp_ref: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending | granted
    created_at: Mapped[datetime] = created()


class Subscription(Base):
    """Mock of Applink subscription state."""
    __tablename__ = "subscriptions"
    id: Mapped[int] = pk()
    phone: Mapped[str] = mapped_column(Protected("Subscription.phone", searchable=True))
    kind: Mapped[str] = mapped_column(String(20))  # village_doctor | kemon_achen
    status: Mapped[str] = mapped_column(String(12), default="active")
    created_at: Mapped[datetime] = created()


class Charge(Base):
    """One CaaS charge. externalTrxId is saved before Applink is called, so a retry never starts a second charge."""
    __tablename__ = "charges"
    id: Mapped[int] = pk()
    case_id: Mapped[int | None] = fk("cases")
    phone: Mapped[str] = mapped_column(Protected("Charge.phone", searchable=True))
    amount: Mapped[str] = mapped_column(String(12))  # Applink sends and takes amounts as strings, e.g. "10.00"
    external_trx_id: Mapped[str] = mapped_column(String(40), unique=True)
    reference: Mapped[str] = mapped_column(String(64), default="")  # requestCorrelator from /caas/direct/debit
    # started | otp_sent | verified | settled | failed
    status: Mapped[str] = mapped_column(String(12), default="started")
    detail: Mapped[str] = mapped_column(String(200), default="")
    internal_trx_id: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = created()


class Facility(Base):
    __tablename__ = "facilities"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(60))
    union: Mapped[str] = mapped_column(String(80))
    upazila: Mapped[str] = mapped_column(String(80))
    district: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(32))
    emergency: Mapped[bool] = mapped_column(Boolean, default=True)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = pk()
    kind: Mapped[str] = mapped_column(String(24))  # sms_in | sms_out | ussd | rule | llm | doctor | alert | system
    case_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actor: Mapped[str] = mapped_column(String(80), default="system")
    summary: Mapped[str] = mapped_column(Text)
    detail: Mapped[dict | None] = mapped_column(Protected("AuditLog.detail", structured=True), nullable=True)
    created_at: Mapped[datetime] = created()


class InboundReceipt(Base):
    __tablename__ = "inbound_receipts"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = created()


class Outbox(Base):
    """Mock Applink: every message Ashwas sends lands here; the phone simulator reads it."""
    __tablename__ = "outbox"
    demo_owner: Mapped[str | None] = mapped_column(String(64), nullable=True, default=lambda: demo_scope.get())
    id: Mapped[int] = pk()
    to: Mapped[str] = mapped_column(Protected("Outbox.to", searchable=True))
    text: Mapped[str] = mapped_column(Protected("Outbox.text"))
    channel: Mapped[str] = mapped_column(String(8), default="sms")  # sms | flash | ussd | otp
    session_id: Mapped[str | None] = mapped_column(Protected("Outbox.session_id", searchable=True), nullable=True)
    ussd_op: Mapped[str | None] = mapped_column(String(8), nullable=True)
    created_at: Mapped[datetime] = created()


class LangPref(Base):
    """Message language chosen for a phone number (patient, family or web account): bn | banglish | en."""
    __tablename__ = "language_prefs"
    phone: Mapped[str] = mapped_column(Protected("LangPref.phone", searchable=True), primary_key=True)
    lang: Mapped[str] = mapped_column(String(8))


class UssdSession(Base):
    __tablename__ = "ussd_sessions"
    id: Mapped[str] = mapped_column(Protected("UssdSession.id", searchable=True), primary_key=True)
    phone: Mapped[str] = mapped_column(Protected("UssdSession.phone", searchable=True))
    state: Mapped[str] = mapped_column(String(32), default="root")
    data: Mapped[dict] = mapped_column(Protected("UssdSession.data", structured=True), default=dict)
    created_at: Mapped[datetime] = created()
