"""`python -m app.worker`: the one process that sends Kemon Achen reminders in production.

Run exactly one. Even so, each tick takes a Postgres advisory lock, and each dose is claimed with a
conditional UPDATE before its SMS goes out, so two ticks at once still send every dose once.
"""
import logging
import time

from sqlalchemy import text, delete
from datetime import datetime, timedelta
from app.db.models import LoginCode, AuthSession, Outbox

from app import config
from app.db.session import session
from app.kemon_achen import service as kemon_achen
from app.logs import setup_logging

log = logging.getLogger("ashwas.worker")
last_tick = None
TICK_LOCK = 4242_0001  # any constant shared by every process that runs ticks


def reminder_tick() -> None:
    global last_tick
    with session() as s:
        if config.DATABASE_URL.startswith("postgresql") and not s.scalar(text(f"select pg_try_advisory_xact_lock({TICK_LOCK})")):
            return  # another process is ticking right now
        now = datetime.now()
        s.execute(delete(AuthSession).where(AuthSession.expires_at < now))
        s.execute(delete(LoginCode).where(LoginCode.expires_at < now - timedelta(hours=1)))
        if config.SANDBOX:
            s.execute(delete(Outbox).where(Outbox.created_at < now - timedelta(days=1)))
        kemon_achen.tick(s)  # commits, which releases the lock
        last_tick = datetime.now()


def main(interval: float = 60) -> None:
    setup_logging()
    problems = config.live_config_problems() + config.production_problems()
    if problems:
        raise RuntimeError("; ".join(problems))
    from app.db.session import verify_database
    verify_database()
    log.info("reminder worker started", extra={"interval_s": interval})
    while True:
        started = time.monotonic()
        try:
            reminder_tick()
        except Exception:
            log.exception("reminder tick failed")
        time.sleep(max(1.0, interval - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
