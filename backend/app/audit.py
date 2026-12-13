from sqlalchemy.orm import Session

from app.db.models import AuditLog
from app.logs import mask


def log(s: Session, kind: str, summary: str, detail: dict | None = None, case_id: int | None = None,
        actor: str = "system") -> None:
    """Add an audit row to the caller's transaction (the caller commits)."""
    if kind in {"sms_in", "sms_out", "ussd", "alert"}:
        summary, actor = kind.replace("_", " "), "system"
        detail = {k: v for k, v in (detail or {}).items() if k in {"flash", "parts"}}
    elif kind in {"llm", "rule"}:
        summary = "Case processing" if case_id else "Monitoring event"
    elif kind == "system" and not (summary.startswith(("patient #", "doctor ", "applink "))):
        summary = "System event"
        if actor != "cli":
            actor = "system"
    if detail and kind != "decision":
        detail = {k: v for k, v in detail.items() if k not in {"to", "phone", "family", "ref", "session", "text", "notes"}}
    s.add(AuditLog(kind=kind, summary=mask(summary)[:500], detail=detail, case_id=case_id, actor=mask(actor)[:80]))
