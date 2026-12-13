import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data"

load_dotenv(ROOT / ".env")


def env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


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
