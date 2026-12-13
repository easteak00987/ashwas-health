"""Final audit, section B: delete my data, change phone number, doctor approval SMS."""
from sqlalchemy import func, select

from app.db.models import AuditLog, Case, Checkin, FamilyContact, Patient, Schedule, User
from app.db.session import session
from tests.conftest import SANDBOX_ADMIN, SANDBOX_DOCTOR, sign_in
from tests.test_security import c, enrol, family_client, new_client, sms  # noqa: F401, F811  (c is a fixture)

PATIENT, FAMILY = "01710000002", "01710000003"


def inbox(c, phone):
    return [m["text"] for m in c.get("/demo/outbox", params={"phone": phone}).json()]


def count(model, *where):
    with session() as s:
        return s.scalar(select(func.count()).select_from(model).where(*where))


def test_patient_stop_offers_deletion_and_muchun_deletes(c):
    sign_in(c)
    pid = enrol(c, PATIENT, FAMILY)
    c.post("/demo/advance", json={"hours": 24})
    sms(c, PATIENT, "STOP")
    assert "MUCHUN" in inbox(c, PATIENT)[-1] and len(inbox(c, PATIENT)[-1]) <= 160
    sms(c, PATIENT, "MUCHUN")
    assert "muche fela holo" in inbox(c, PATIENT)[-1]
    assert count(Patient, Patient.id == pid) == 0
    assert count(Schedule, Schedule.patient_id == pid) == 0 and count(FamilyContact, FamilyContact.patient_id == pid) == 0
    assert count(User, User.phone == FAMILY) == 0
    assert count(Case) > 0  # the doctors' record of the case stays, without the patient link
    with session() as s:
        assert all(c.patient_id is None for c in s.scalars(select(Case)))


def test_family_can_stop_and_delete_their_account(c):
    sign_in(c)
    pid = enrol(c, PATIENT, FAMILY)
    fam = family_client(FAMILY)
    assert fam.post(f"/kemon/patients/{pid}/stop").status_code == 200
    with session() as s:
        assert not s.get(Patient, pid).enrolled
    assert fam.post("/account/delete").status_code == 200
    assert fam.get("/auth/me").status_code == 401
    assert count(User, User.phone == FAMILY) == 0 and count(FamilyContact, FamilyContact.phone == FAMILY) == 0
    assert count(Patient, Patient.id == pid) == 1  # the patient's own record is theirs to delete


def test_doctor_closes_account_but_their_approvals_stay(c):
    sign_in(c)
    sms(c, "01710000001", "purush 35 jor 2 din dibo napa 500 + ace 500")
    case = c.get("/cases").json()[0]
    c.post(f"/cases/{case['id']}/approve", json={})
    assert c.post("/account/delete").status_code == 200
    assert c.get("/cases").status_code == 401
    with session() as s:
        doc = s.scalar(select(User).where(User.status == "closed"))
        assert doc and doc.phone.startswith("closed-") and doc.bmdc
    with new_client() as admin:
        sign_in(admin, SANDBOX_ADMIN)
        assert admin.get(f"/cases/{case['id']}").json()["review"][0]["bmdc"] == doc.bmdc
    assert c.post("/auth/code", json={"phone": SANDBOX_DOCTOR}).json() == {"sent": True}  # no account any more


def test_admin_deletes_a_patient_on_request_and_it_is_audited(c):
    sign_in(c)
    pid = enrol(c, PATIENT, FAMILY)
    assert c.post(f"/admin/patients/{pid}/delete").status_code == 403
    with new_client() as admin:
        sign_in(admin, SANDBOX_ADMIN)
        assert admin.post(f"/admin/patients/{pid}/delete").status_code == 200
        assert admin.post(f"/admin/patients/{pid}/delete").status_code == 404
    assert count(Patient, Patient.id == pid) == 0 and count(Checkin, Checkin.patient_id == pid) == 0
    with session() as s:
        row = s.scalar(select(AuditLog).where(AuditLog.summary.like(f"patient #{pid} data deleted%")))
        assert row and row.actor.startswith("admin")


def test_change_phone_needs_a_code_sent_to_the_new_number(c):
    sign_in(c)
    enrol(c, PATIENT, FAMILY)
    fam = family_client(FAMILY)
    assert fam.post("/account/phone/code", json={"phone": SANDBOX_DOCTOR}).status_code == 409  # taken
    code = fam.post("/account/phone/code", json={"phone": "01910000003"}).json()["sandbox_code"]
    assert fam.post("/account/phone/verify", json={"phone": "01910000003", "code": "000000" if code != "000000" else "111111"}).status_code == 400
    assert fam.post("/account/phone/verify", json={"phone": "01910000003", "code": code}).json()["phone"] == "01910000003"
    assert count(FamilyContact, FamilyContact.phone == "01910000003") == 1  # alerts follow the new number
    assert fam.get("/kemon/patients").json()  # still sees their patient


def test_doctor_gets_an_sms_when_approved_or_rejected(c):
    for phone, name, approve, word in (("01812345680", "Dr Yes", True, "approved"), ("01812345681", "Dr No", False, "not approved")):
        c.post("/auth/signup", json={"name": name, "phone": phone, "bmdc": "A-12121"})
        with new_client() as admin:
            sign_in(admin, SANDBOX_ADMIN)
            doc = next(d for d in admin.get("/admin/doctors").json() if d["name"] == name)
            admin.post(f"/admin/doctors/{doc['id']}", json={"approve": approve})
        assert word in inbox(c, phone)[-1]
