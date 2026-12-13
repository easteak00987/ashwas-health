"""Clinician-ordered follow-ups. Never parse or classify a result."""
from datetime import timedelta
from statistics import mean
from sqlalchemy import select, update
from app import clock, config
from app.applink.client import client
from app.db.models import Case, FollowUp, Patient, Prescription, FamilyContact, Vital

TESTS = {"bp": "BP", "hba1c": "HbA1c"}


def tick(s, now):
    rows = s.execute(select(FollowUp, Patient, Case).join(Case, FollowUp.case_id==Case.id)
        .join(Patient, Patient.id==Case.patient_id).join(Prescription, Prescription.case_id==Case.id)
        .where(Prescription.status=="active", Prescription.patient_id==Patient.id, Patient.enrolled.is_(True),
               FollowUp.due_at<=now, FollowUp.state=="pending", Case.status=="approved"))
    for order, patient, case in rows:
        if not s.execute(update(FollowUp).where(FollowUp.id==order.id,
                FollowUp.state=="pending").values(state="sent")).rowcount:
            continue
        contacts = s.scalars(select(FamilyContact.phone).where(FamilyContact.patient_id==patient.id))
        for phone in {patient.phone, *contacts}:
            client(s).send_sms(phone, f"Kemon Achen: {TESTS[order.kind]} test er shomoy hoyeche. Daktar ke report dekhan.",
                               case_id=case.id)


def result(s, vd, text):
    parts = text.split(maxsplit=2)
    ok = False
    if len(parts)==3 and len(parts[2])<=160:
        case_id = select(Case.id).join(Patient, Patient.id==Case.patient_id).where(
            Case.code==parts[1].upper(), Case.village_doctor_id==vd.id, Patient.enrolled.is_(True))
        ok = s.execute(update(FollowUp).where(FollowUp.case_id.in_(case_id),
            FollowUp.state=="sent").values(state="review", value=parts[2])).rowcount
    client(s).send_sms(vd.phone, "MBBS doctor review er jonno pathano holo." if ok else "RESULT <case code> <report> check korun.")


def rising(values, threshold):
    if len(values)<7:
        return False
    averages = [mean(values[i:i+3]) for i in range(len(values)-2)]
    slope = (averages[-1]-averages[0])/(len(averages)-1)
    return slope>0 and averages[-1]-averages[0]>=threshold and all(
        b>a for a,b in zip(averages,averages[1:]))


def trend(s, patient, kind, value):
    # Experimental sandbox defaults require sign-off for production.
    if not config.SANDBOX and config.env("TREND_SIGNED_OFF")!="true":
        return False
    now = clock.now()
    rows = s.scalars(select(Vital).where(Vital.patient_id==patient.id, Vital.kind==kind,
                      Vital.created_at>=now-timedelta(days=14), Vital.created_at<=now))
    daily = {}
    for row in rows:
        daily.setdefault(row.created_at.date(), []).append(row.value1)
    daily.setdefault(now.date(), []).append(value)
    series = []
    for i in range(14):
        day = now.date()-timedelta(days=i)
        if day not in daily:
            break
        series.append(mean(daily[day]))
    threshold = float(config.env("TREND_BP_DELTA","10") if kind=="bp" else config.env("TREND_SUGAR_DELTA","2"))
    return rising(series[::-1],threshold)


def unusual(counts):
    baseline = counts[0]
    for value in counts[1:-1]:
        baseline = 0.4*value + 0.6*baseline
    return counts[-1] >= max(3, baseline + 3*(max(1,baseline)**0.5))
