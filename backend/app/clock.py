"""Demo clock. With DEMO_TIME_ACCELERATION the demo can fast-forward time to fire reminders."""
from datetime import datetime, timedelta

_offset = timedelta()


def now() -> datetime:
    return datetime.now() + _offset


def advance(hours: float) -> datetime:
    global _offset
    _offset += timedelta(hours=hours)
    return now()


def reset() -> None:
    global _offset
    _offset = timedelta()
