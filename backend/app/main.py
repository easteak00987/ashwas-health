from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import config
from app.api import router
from app.db.models import Doctor
from app.db.session import init_db, session
from app.db.seed import seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with session() as s:
        if not s.query(Doctor).first():  # fresh clone: load the demo data
            seed()
    yield


app = FastAPI(title="Ashwas backend", version="0.1.0", lifespan=lifespan)
app.include_router(router)


@app.get("/health")
def health():
    return {"ok": True, "applink_mode": config.APPLINK_MODE}
