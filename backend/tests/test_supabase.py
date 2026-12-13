import pytest
from sqlalchemy.engine import make_url
from app.db.supabase import connection_url
from app.db import seed


def test_verified_connection(tmp_path):
    settings = tmp_path / ".env.supabase"
    settings.write_text("DB_HOST=aws-0-region.pooler.supabase.com\nDB_USER=postgres.test\nDB_PASSWORD='p@ss:/%#${a}'\n")
    with pytest.raises(ValueError):
        connection_url(tmp_path)
    (tmp_path / "supabase-ca.crt").touch()
    url = make_url(connection_url(tmp_path))
    assert url.port == 5432 and url.query["sslmode"] == "verify-full"
    assert url.password == "p@ss:/%#${a}"
    settings.write_text(settings.read_text().replace(".com", ".com.example.org"))
    with pytest.raises(ValueError):
        connection_url(tmp_path)


def test_postgres_reset_blocked(monkeypatch):
    monkeypatch.setattr(seed.engine.dialect, "name", "postgresql")
    with pytest.raises(RuntimeError, match="SQLite"):
        seed.seed()
