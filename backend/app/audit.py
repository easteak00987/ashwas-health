from sqlalchemy.orm import Session

from app.db.models import AuditLog


def log(s: Session, kind: str, summary: str, detail: dict | None = None, case_id: int | None = None,
        actor: str = "system") -> None:
    """Add an audit row to the caller's transaction (the caller commits)."""
    s.add(AuditLog(kind=kind, summary=summary[:500], detail=detail, case_id=case_id, actor=actor))
