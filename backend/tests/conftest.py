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
