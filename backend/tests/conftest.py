import os
import tempfile

# Tests use their own database file and never touch a real LLM or Applink.
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.gettempdir()}/ashwas_test.db".replace("\\", "/")
for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
    os.environ[key] = ""
os.environ["APPLINK_MODE"] = "mock"

import pytest  # noqa: E402


@pytest.fixture
def fresh_db():
    from app.db.seed import seed

    seed()

SANDBOX_DOCTOR = "01710000091"
SANDBOX_ADMIN = "01710000090"


def sign_in(c, phone=SANDBOX_DOCTOR):
    """Gives a TestClient a session for a sandbox account (the code flow itself is tested in test_auth.py)."""
    from fastapi import Response
    from sqlalchemy import select

    from app import auth
    from app.db.models import User
    from app.db.session import session

    r = Response()
    with session() as s:
        auth.start_session(s, s.scalar(select(User).where(User.phone == phone)), r)
    token = r.headers["set-cookie"].split(";")[0].split("=", 1)[1]
    c.cookies.set(auth.COOKIE, token)
    return c


@pytest.fixture(autouse=True)
def _no_rate_limit_carryover():
    from app import auth

    auth._hits.clear()
