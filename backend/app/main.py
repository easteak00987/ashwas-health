import logging
import sys
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, select

from app import config
from app.api import demo, router
from app.db.models import Base, User
from app.db.session import engine, init_db, session
from app.kemon_achen import service as kemon_achen

log = logging.getLogger("ashwas")
MAX_BODY = 64 * 1024  # bytes; an SMS case is a few hundred


@asynccontextmanager
async def lifespan(app: FastAPI):
    if problems := config.live_config_problems():
        raise RuntimeError("APPLINK_MODE=live, but " + "; ".join(problems) + ". Use APPLINK_MODE=mock until then.")
    if problems := config.production_problems():
        raise RuntimeError("APP_ENV=production, but " + "; ".join(problems) + ".")
    if config.SANDBOX:
        from app.db.seed import seed

        if schema_outdated():
            seed()  # sandbox database only: rebuild it when the models changed since it was created
        init_db()
        with session() as s:
            if not s.scalar(select(User.id).limit(1)):  # fresh clone: load the sandbox data
                seed()
    else:
        if schema_outdated():  # real data: never wipe it
            raise RuntimeError("database schema is out of date; migrate it before starting")
        init_db()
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


def create_app() -> FastAPI:
    app = FastAPI(title="Ashwas backend", version="0.1.0", lifespan=lifespan,
                  docs_url="/docs" if config.SANDBOX else None, redoc_url=None, openapi_url="/openapi.json" if config.SANDBOX else None)
    app.add_middleware(CORSMiddleware, allow_origins=[config.SITE_URL], allow_credentials=True,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    @app.middleware("http")
    async def body_limit(request: Request, call_next):
        if int(request.headers.get("content-length") or 0) > MAX_BODY:
            return JSONResponse({"detail": "Request too large."}, status_code=413)
        return await call_next(request)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        log.exception("unhandled error on %s %s", request.method, request.url.path)  # details stay in the server log
        return JSONResponse({"detail": "Something went wrong. Please try again."}, status_code=500)

    app.include_router(router)
    if config.SANDBOX:
        app.include_router(demo)
    return app


app = create_app()
