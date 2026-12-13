import sys
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from sqlalchemy import inspect

from app import config
from app.api import router
from app.db.models import Base, Doctor
from app.db.session import engine, init_db, session
from app.db.seed import seed
from app.kemon_achen import service as kemon_achen


@asynccontextmanager
async def lifespan(app: FastAPI):
    if problems := config.live_config_problems():
        raise RuntimeError("APPLINK_MODE=live, but " + "; ".join(problems) + ". Use APPLINK_MODE=mock until then.")
    if schema_outdated():
        if config.APPLINK_MODE == "live":  # real data: never wipe it
            raise RuntimeError("database schema is out of date; migrate it before starting in live mode")
        seed()  # demo database only: rebuild it when the models changed since it was created
    init_db()
    with session() as s:
        if not s.query(Doctor).first():  # fresh clone: load the demo data
            seed()
    scheduler = None
    if "pytest" not in sys.modules:  # tests call tick() themselves
        scheduler = BackgroundScheduler()
        scheduler.add_job(reminder_tick, "interval", seconds=60)
        scheduler.start()
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


def reminder_tick() -> None:
    with session() as s:
        kemon_achen.tick(s)


def schema_outdated() -> bool:
    insp = inspect(engine)
    for table in Base.metadata.sorted_tables:
        if insp.has_table(table.name):
            have = {c["name"] for c in insp.get_columns(table.name)}
            if {c.name for c in table.columns} - have:
                return True
    return False


app = FastAPI(title="Ashwas backend", version="0.1.0", lifespan=lifespan)
app.include_router(router)


@app.get("/health")
def health():
    return {"ok": True, "applink_mode": config.APPLINK_MODE}
