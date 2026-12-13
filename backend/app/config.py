import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data"

load_dotenv(ROOT / ".env")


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

LLM_PROVIDER = env("LLM_PROVIDER", "anthropic")
LLM_MODEL = env("LLM_MODEL")
APPLINK_MODE = env("APPLINK_MODE", "mock")
APPLINK_BASE_URL = env("APPLINK_BASE_URL", "https://api.applink.com.bd")
APPLINK_APP_ID = env("APPLINK_APP_ID")
APPLINK_API_KEY = env("APPLINK_API_KEY")
APPLINK_SMS_KEYWORD = env("APPLINK_SMS_KEYWORD", "")  # Applink delivers MO SMS with the keyword in front
APPLINK_USSD_PUSH_ENABLED = env("APPLINK_USSD_PUSH_ENABLED", "false").lower() == "true"
DATABASE_URL = env("DATABASE_URL", f"sqlite:///{(BACKEND_DIR / 'ashwas.db').as_posix()}")
DEMO_TIME_ACCELERATION = env("DEMO_TIME_ACCELERATION", "true").lower() == "true"


def live_config_problems() -> list[str]:
    """Why APPLINK_MODE=live cannot start: missing or placeholder credentials are never sent to Applink."""
    if APPLINK_MODE != "live":
        return []
    return [f"{name} is not set (put the real value in .env)" for name, value in
            (("APPLINK_APP_ID", APPLINK_APP_ID), ("APPLINK_API_KEY", APPLINK_API_KEY))
            if not value or value.startswith("<") or value.endswith(">")]
