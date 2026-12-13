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
