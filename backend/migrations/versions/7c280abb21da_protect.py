"""Protect PostgreSQL fields and isolate simulator reads."""
import sqlalchemy as sa
from alembic import op
from app.db.protected import Protected, cipher

revision = "7c280abb21da"
down_revision = "d19e4fc011ad"

# Prefixes denote searchable fields (=) and structured fields (+).
FIELDS = {
    "audit_log": "AuditLog +detail",
    "login_codes": "LoginCode =phone",
    "outbox": "Outbox =to text =session_id",
    "subscriptions": "Subscription =phone",
    "users": "User name =phone",
    "ussd_sessions": "UssdSession =id =phone +data",
    "village_doctors": "VillageDoctor name =phone",
    "patients": "Patient name =phone",
    "cases": "Case raw_text +answers =family_phone +extraction +plan +notes ai_summary draft_reply final_reply",
    "family_contacts": "FamilyContact name =phone",
    "vitals": "Vital +value1 +value2",
    "alerts": "Alert =to_phone text",
    "case_messages": "CaseMessage text",
    "charges": "Charge =phone",
    "extractions": "ExtractionRow +data",
    "followups": "FollowUp value",
    "review_actions": "ReviewAction reply_text",
    "verdicts": "VerdictRow +plan +notes",
    "prescription_items": "PrescriptionItem generic brand dose_text",
    "checkins": "Checkin answer",
}


def upgrade():
    for table in ("cases","outbox","users"):
        op.add_column(table, sa.Column("demo_owner",sa.String(64),nullable=True))
    conn = op.get_bind()
    if conn.dialect.name != "postgresql":
        return
    cipher()
    for table, spec in FIELDS.items():
        model, *names = spec.split()
        fields = {n.lstrip("=+"): Protected(model+"."+n.lstrip("=+"), n.startswith("="), n.startswith("+"))
                  for n in names}
        changes = []
        for name, field in fields.items():
            if not field.structured:
                changes.append(f'ALTER COLUMN "{name}" TYPE TEXT')
            elif table=="vitals":
                changes.append(f'ALTER COLUMN "{name}" TYPE JSON USING to_json("{name}")')
        if changes:
            conn.exec_driver_sql(f'ALTER TABLE "{table}" ' + ", ".join(changes))
        assignments = ", ".join(f'"{k}" = :v_{k}' for k in fields)
        statement = sa.text(f'UPDATE "{table}" SET {assignments} WHERE id = :old_id').bindparams(
            *(sa.bindparam("v_"+k, type_=field) for k,field in fields.items()))
        for row in conn.exec_driver_sql(f'SELECT * FROM "{table}"').mappings():
            conn.execute(statement, {"old_id":row["id"], **{"v_"+k:row[k] for k in fields}})
    conn.exec_driver_sql("""UPDATE audit_log SET actor='system', summary=kind
                            WHERE kind IN ('sms_in','sms_out','ussd','alert','llm','rule','system')""")


def downgrade():
    raise RuntimeError("Restore the verified pre-encryption snapshot to roll back.")
