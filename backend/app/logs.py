"""Structured JSON logs with a request id, and no personal data: phone numbers, referral tokens and
Applink passwords are masked in every record, whoever wrote it (our code, uvicorn, libraries)."""
import contextvars
import json
import logging
import re
import sys
from datetime import datetime, timezone

request_id: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="")

MASKS = [
    (re.compile(r"(?<!\d)(?:\+?880[\s-]?|0)1[3-9](?:[\s-]?\d){5}((?:[\s-]?\d){3})(?!\d)"), r"01*****\1"),  # keep the last 3 digits
    (re.compile(r"(/r/)[A-Za-z0-9_-]{8,}"), r"\1[token]"),
    (re.compile(r"(\"?(?:password|apiKey|api_key|code|otp)\"?\s*[:=]\s*\"?)[^\",\s}]+", re.I), r"\1[redacted]"),
    (re.compile(r"(ashwas_session=)[^;\s]+"), r"\1[redacted]"),
]


def mask(text: str) -> str:
    for pattern, repl in MASKS:
        text = pattern.sub(repl, text)
    return text


class JsonFormatter(logging.Formatter):
    STANDARD = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime"}

    def format(self, record: logging.LogRecord) -> str:
        out = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "level": record.levelname,
               "logger": record.name, "msg": mask(record.getMessage())}
        if rid := request_id.get():
            out["request_id"] = rid
        out.update({k: v for k, v in vars(record).items() if k not in self.STANDARD})
        if record.exc_info:
            out["exc"] = mask(self.formatException(record.exc_info))
        return mask(json.dumps(out, default=str))


def scrub_event(event: dict, hint: dict | None = None) -> dict:
    """Sentry before_send: no request bodies, cookies, headers or query strings; phones and codes masked in text."""
    req = event.get("request") or {}
    for key in ("data", "cookies", "headers", "query_string", "env"):
        req.pop(key, None)
    event.pop("user", None)
    if isinstance(event.get("message"), str):
        event["message"] = mask(event["message"])
    if isinstance(event.get("logentry"), dict):
        event["logentry"] = {"message": mask(str(event["logentry"].get("message", "")))}
    for exc in (event.get("exception") or {}).get("values", []):
        exc["value"] = mask(str(exc.get("value", "")))
        for frame in (exc.get("stacktrace") or {}).get("frames", []):
            frame.pop("vars", None)  # local variables can hold message text and phone numbers
    for crumb in (event.get("breadcrumbs") or {}).get("values", []):
        crumb.pop("data", None)
        if isinstance(crumb.get("message"), str):
            crumb["message"] = mask(crumb["message"])
    return event


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers[:] = []
        lg.propagate = True
