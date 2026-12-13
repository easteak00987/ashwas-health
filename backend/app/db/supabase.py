"""Opt-in session-pooler connection. Run python -m app.db.supabase to check it."""
from pathlib import Path
import re

from dotenv import dotenv_values
from sqlalchemy import URL, create_engine, text


def connection_url(root: Path, *, runtime=False):
    settings = dotenv_values(root / (".env.supabase.runtime" if runtime else ".env.supabase"), interpolate=False)
    host = settings.get("DB_HOST") or ""
    user = settings.get("DB_USER") or ""
    password = settings.get("DB_PASSWORD") or ""
    ca = root / "supabase-ca.crt"
    if not re.fullmatch(r"[a-z0-9-]+\.pooler\.supabase\.com", host):
        raise ValueError("Expected a Supabase shared session pooler host")
    if not re.fullmatch(r"[a-z_][a-z0-9_]*\.[a-z0-9]+", user) or not password:
        raise ValueError("Supply the pooler username and database password")
    if runtime and not user.startswith("ashwas_app."):
        raise ValueError("Use the restricted Ashwas role for runtime access")
    if not ca.is_file():
        raise ValueError("Missing Supabase CA certificate")
    return URL.create("postgresql+psycopg", username=user, password=password, host=host,
                      port=5432, database="postgres",
                      query={"sslmode": "verify-full", "sslrootcert": str(ca.resolve()),
                             "connect_timeout": "10", "gssencmode": "disable"}).render_as_string(hide_password=False)


def check():
    url = connection_url(Path(__file__).resolve().parents[3])
    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            if conn.scalar(text("SELECT 1")) != 1 or not conn.connection.driver_connection.pgconn.ssl_in_use:
                raise RuntimeError("TLS check failed")
            print("Supabase connection verified with TLS and a read-only query.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        check()
    except Exception as exc:
        raise SystemExit(f"Supabase check failed ({type(exc).__name__}). Connection details suppressed.") from None
