from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app import config
from app.db.models import Base

def build_engine(url):
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    return create_engine(url, pool_pre_ping=True, pool_recycle=600, pool_size=3,
                         max_overflow=2, pool_timeout=10, hide_parameters=True,
                         connect_args={"connect_timeout": 10})


engine = build_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(engine)


def get_db():
    """FastAPI dependency."""
    with SessionLocal() as s:
        yield s


@contextmanager
def session() -> Session:
    with SessionLocal() as s:
        yield s


def verify_database():
    """Check the API and reminder worker against the same environment boundary."""
    if config.APPLINK_TESTING and config.APPLINK_MODE != "live":
        raise RuntimeError("Carrier testing requires live mode with restricted recipients")
    demo = config.SANDBOX and not config.APPLINK_TESTING
    if demo and config.APPLINK_MODE != "mock":
        raise RuntimeError("Live sandbox traffic requires restricted carrier testing")
    if demo and engine.dialect.name == "sqlite":
        return
    if engine.dialect.name != "postgresql":
        raise RuntimeError("PostgreSQL required for carrier testing and production")
    if not (engine.url.host or "").endswith(".supabase.com"):
        return
    expected = "ashwas" if demo else ("ashwas_carrier" if config.APPLINK_TESTING else "ashwas_production")
    with engine.connect() as conn:
        identity = conn.exec_driver_sql("SELECT current_schema(), current_user").one()
        if identity != (expected, expected + "_app"):
            raise RuntimeError("Wrong Supabase role or schema for this environment")
        if engine.url.query.get("sslmode") != "verify-full" or not conn.connection.driver_connection.pgconn.ssl_in_use:
            raise RuntimeError("Supabase requires certificate-verified TLS")
