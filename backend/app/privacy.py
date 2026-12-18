"""Deleting people's data on request. Clinical records of who approved what stay (the law needs them);
everything that identifies a patient or a family member, or follows them day to day, goes."""
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app import audit
from app.db.models import (LangPref, FollowUp, Alert, AuthSession, Case, Checkin, Consent, FamilyContact, Prescription, PrescriptionItem,
                           RuleHitRow, Schedule, Subscription, User, UssdSession, Vital, Patient)


def _drop_family_user_if_unlinked(s: Session, phone: str) -> None:
    if s.scalar(select(FamilyContact.id).where(FamilyContact.phone == phone)):
        return  # still the family contact of another patient
    s.execute(delete(LangPref).where(LangPref.phone == phone))
    user = s.scalar(select(User).where(User.phone == phone, User.role == "family"))
    if user:
        s.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
        s.delete(user)


def delete_patient(s: Session, p: Patient, by: str) -> None:
    """The patient's Kemon Achen record: reminders, check-ins, readings, alerts, consent, family links, subscriptions.
    Cases stay as the village doctor's and reviewing doctor's record, unlinked from the patient."""
    pid, family = p.id, [f.phone for f in s.scalars(select(FamilyContact).where(FamilyContact.patient_id == p.id))]
    rx = select(Prescription.id).where(Prescription.patient_id == pid)
    for model in (Schedule, Checkin, Vital, Alert, Consent, FamilyContact):
        s.execute(delete(model).where(model.patient_id == pid))
    s.execute(delete(PrescriptionItem).where(PrescriptionItem.prescription_id.in_(rx)))
    s.execute(delete(Prescription).where(Prescription.patient_id == pid))
    s.execute(update(RuleHitRow).where(RuleHitRow.patient_id == pid).values(patient_id=None))
    s.execute(delete(FollowUp).where(FollowUp.case_id.in_(select(Case.id).where(Case.patient_id == pid))))
    s.execute(update(Case).where(Case.patient_id == pid).values(patient_id=None))
    s.execute(delete(Subscription).where(Subscription.phone.in_([p.phone, *family]), Subscription.kind == "kemon_achen"))
    s.execute(delete(UssdSession).where(UssdSession.phone == p.phone))
    s.execute(delete(LangPref).where(LangPref.phone == p.phone))
    s.execute(delete(UssdSession).where(UssdSession.id == f"sms-{p.phone}"))
    s.delete(p)
    s.flush()
    for phone in family:
        _drop_family_user_if_unlinked(s, phone)
    audit.log(s, "system", f"patient #{pid} data deleted by {by}", {"patient_id": pid}, actor=by)


def delete_family_account(s: Session, user: User) -> None:
    """A son or daughter leaves: no more alerts or summaries to them, and their account is gone.
    The patient's own reminders continue (the patient consented to those)."""
    s.execute(delete(FamilyContact).where(FamilyContact.phone == user.phone))
    s.execute(delete(Subscription).where(Subscription.phone == user.phone, Subscription.kind == "kemon_achen"))
    s.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    audit.log(s, "system", f"family account #{user.id} deleted by its owner", {"user_id": user.id}, actor="family")
    s.delete(user)


def close_doctor(s: Session, user: User) -> None:
    """A doctor closes their account. Name and BMDC number stay on the cases they reviewed; the phone number,
    sessions and access go."""
    user.status, user.phone = "closed", f"closed-{user.id}"
    s.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    audit.log(s, "system", f"doctor {user.name} (BMDC {user.bmdc}) closed their account", {"user_id": user.id},
              actor=user.name)
