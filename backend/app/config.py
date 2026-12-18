import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data"

profile = os.getenv("ASHWAS_PROFILE")
if profile:
    if profile not in ("carrier", "production") or not (ROOT / f".env.{profile}").is_file():
        raise RuntimeError("Missing or invalid Ashwas profile")
    load_dotenv(ROOT / f".env.{profile}", interpolate=False)
else:
    load_dotenv(ROOT / ".env")
load_dotenv(ROOT / ".env.privacy", interpolate=False)


def env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


APP_ENV = env("APP_ENV", "sandbox")  # production | sandbox
if APP_ENV not in ("production", "sandbox"):
    raise RuntimeError(f"APP_ENV must be production or sandbox, not {APP_ENV!r}")
SANDBOX = APP_ENV == "sandbox"
SITE_URL = env("SITE_URL", "http://localhost:3000").rstrip("/")
SESSION_HOURS = float(env("SESSION_HOURS", "12"))
# Applink signs nothing: restrict webhooks to its egress IPs (ask support@applink.com.bd for the list).
APPLINK_ALLOWED_IPS = {ip.strip() for ip in env("APPLINK_ALLOWED_IPS").split(",") if ip.strip()}
# Reverse proxies whose X-Forwarded-For we believe (the Next.js server, nginx).
TRUSTED_PROXIES = {ip.strip() for ip in env("TRUSTED_PROXIES", "127.0.0.1,::1").split(",") if ip.strip()}

LLM_PROVIDER = env("LLM_PROVIDER", "gemini")
GEMINI_FREE = env("GEMINI_FREE_TIER", "true").lower() == "true"
LLM_MODEL = env("LLM_MODEL")
LLM_FALLBACK = env("LLM_FALLBACK")  # second provider, used when the first one's daily limit is reached
APPLINK_MODE = env("APPLINK_MODE", "mock")
APPLINK_BASE_URL = env("APPLINK_BASE_URL", "https://api.applink.com.bd")
APPLINK_APP_ID = env("APPLINK_APP_ID")
APPLINK_API_KEY = env("APPLINK_API_KEY")
APPLINK_PROXY_URL = env("FIXIE_URL")
APPLINK_TEST_NUMBERS = {part.strip() for part in env("APPLINK_TEST_NUMBERS").split(",") if part.strip()}
APPLINK_FREE_REGISTRATION_CONFIRMED = env("APPLINK_FREE_REGISTRATION_CONFIRMED").lower() == "true"
APPLINK_TESTING = env("APPLINK_TESTING").lower() == "true"
# Testing callbacks without an IP list are paused unless set to false: then only whitelisted senders and our app ID pass
APPLINK_OUTBOUND_ONLY = env("APPLINK_OUTBOUND_ONLY", str(
    APPLINK_TESTING and APPLINK_MODE == "live" and not APPLINK_ALLOWED_IPS)).lower() == "true"
EMBEDDED_WORKER = env("EMBEDDED_WORKER").lower() == "true"
APPLINK_SMS_KEYWORD = env("APPLINK_SMS_KEYWORD", "")  # Applink delivers MO SMS with the keyword in front
# Bengali (Unicode) SMS: Applink documents only encodings 0, 240 and 245, so live stays Banglish until Applink
# confirms Unicode delivery. The simulator (mock) shows Bengali. USSD on the carrier is always ASCII.
UNICODE_SMS = env("APPLINK_UNICODE_SMS", "true" if APPLINK_MODE != "live" else "false").lower() == "true"
# Banglish stays the default (it is what every carrier delivers); a number switches with BANGLA / ENGLISH or USSD 8.
SMS_DEFAULT_LANG = env("SMS_DEFAULT_LANG", "banglish")
APPLINK_USSD_PUSH_ENABLED = env("APPLINK_USSD_PUSH_ENABLED", "false").lower() == "true"
# The sandbox gets its own file by default; production must name its database explicitly.
DATABASE_URL = env("DATABASE_URL", f"sqlite:///{(BACKEND_DIR / 'ashwas_sandbox.db').as_posix()}" if SANDBOX else "")
if env("ASHWAS_USE_SUPABASE") == "true" and not env("DATABASE_URL"):
    from app.db.supabase import connection_url

    if not SANDBOX:
        raise RuntimeError("Use a separate production database. This Supabase project contains demo accounts.")
    DATABASE_URL = connection_url(ROOT, runtime=True)
# Sandbox: fictional facilities. Production: the real list (see docs/DATA_SOURCES.md).
FACILITIES_FILE = env("FACILITIES_FILE", "facilities.sandbox.json" if SANDBOX else "facilities.json")
RULES_VERSION = (DATA_DIR / "rules" / "VERSION").read_text(encoding="utf-8").strip()
# Set true only after a registered doctor has signed off this rule-set version.
CLINICAL_RULES_SIGNED_OFF = env("CLINICAL_RULES_SIGNED_OFF", "false").lower() == "true"
ALLOW_UNSIGNED_RULES = env("ALLOW_UNSIGNED_RULES", "false").lower() == "true"
# Sign-in codes are paid SMS: a cap across all numbers per hour stops bulk "SMS pumping".
OTP_GLOBAL_PER_HOUR = int(env("OTP_GLOBAL_PER_HOUR", "300"))
# Cloudflare Turnstile on the code request, only when set (sandbox and local use stay as they are).
TURNSTILE_SECRET_KEY = env("TURNSTILE_SECRET_KEY")
SENTRY_DSN = env("SENTRY_DSN")
DEMO_TIME_ACCELERATION = env("DEMO_TIME_ACCELERATION", "true").lower() == "true"


def production_problems() -> list[str]:
    """Why APP_ENV=production cannot start. Each one is a deliberate stop, not a default to work around."""
    if SANDBOX:
        return []
    problems = []
    if APPLINK_MODE != "live":
        problems.append("production runs only with APPLINK_MODE=live (the mock belongs to the sandbox)")
    if not APPLINK_ALLOWED_IPS:
        problems.append("APPLINK_ALLOWED_IPS is required for production callbacks")
    if APPLINK_TESTING:
        problems.append("Carrier testing must use the isolated sandbox")
    if not DATABASE_URL:
        problems.append("DATABASE_URL is not set")
    if not CLINICAL_RULES_SIGNED_OFF and not ALLOW_UNSIGNED_RULES:
        problems.append(f"clinical rules v{RULES_VERSION} are not signed off by a registered doctor "
                        "(set CLINICAL_RULES_SIGNED_OFF=true after sign-off, or ALLOW_UNSIGNED_RULES=true on purpose)")
    if not (DATA_DIR / FACILITIES_FILE).exists():
        problems.append(f"the facility list {FACILITIES_FILE} is missing")
    return problems


def live_config_problems() -> list[str]:
    """Why APPLINK_MODE=live cannot start: missing or placeholder credentials are never sent to Applink."""
    if APPLINK_MODE != "live":
        return []
    problems = [f"{name} is not set (provide it in the server environment)" for name, value in
            (("APPLINK_APP_ID", APPLINK_APP_ID), ("APPLINK_API_KEY", APPLINK_API_KEY))
            if not value or value.startswith("<") or value.endswith(">") or
            value.lower().startswith(("paste_", "replace_", "your_"))]
    if APPLINK_OUTBOUND_ONLY and not (APPLINK_TESTING and SANDBOX):
        problems.append("Outbound-only operation is restricted to carrier testing")
    if APPLINK_TESTING:
        if not APPLINK_TEST_NUMBERS:
            problems.append("APPLINK_TEST_NUMBERS must list approved Banglalink test numbers")
    return problems
