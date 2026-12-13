import logging
import secrets
import sys
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, select

from app import config
from app.logs import request_id, scrub_event, setup_logging
from app.api import demo, router
from app.db.models import Base, User
from app.db.session import engine, init_db, session
from app.worker import reminder_tick

log = logging.getLogger("ashwas")
MAX_BODY = 64 * 1024  # bytes; an SMS case is a few hundred


@asynccontextmanager
async def lifespan(app: FastAPI):
    if problems := config.live_config_problems():
        raise RuntimeError("APPLINK_MODE=live, but " + "; ".join(problems) + ". Use APPLINK_MODE=mock until then.")
    if not config.SANDBOX and config.LLM_PROVIDER == "gemini" and config.GEMINI_FREE:
        import warnings
        warnings.warn("Free Gemini disabled in production. Verify paid data terms before enabling.")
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
    elif schema_outdated() or tables_missing():  # real data: never create_all, never wipe
        raise RuntimeError("the database schema is not current: run `uv run alembic upgrade head` first")
    scheduler = None
    # Production sends reminders from one separate worker (python -m app.worker), never from each API worker.
    if config.SANDBOX and "pytest" not in sys.modules:  # tests call tick() themselves
        scheduler = BackgroundScheduler()
        scheduler.add_job(reminder_tick, "interval", seconds=60)
        scheduler.start()
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


def schema_outdated() -> bool:
    insp = inspect(engine)
    for table in Base.metadata.sorted_tables:
        if insp.has_table(table.name):
            have = {c["name"] for c in insp.get_columns(table.name)}
            if {c.name for c in table.columns} - have:
                return True
    return False


def tables_missing() -> bool:
    insp = inspect(engine)
    return any(not insp.has_table(t.name) for t in Base.metadata.sorted_tables)


def setup_sentry() -> None:
    """Error monitoring, only when SENTRY_DSN is set. No personal data leaves (see logs.scrub_event)."""
    if not config.SENTRY_DSN:
        return
    import sentry_sdk

    sentry_sdk.init(dsn=config.SENTRY_DSN, environment=config.APP_ENV, send_default_pii=False,
                    include_local_variables=False, max_request_body_size="never", before_send=scrub_event,
                    traces_sample_rate=0)


def create_app() -> FastAPI:
    setup_logging()
    setup_sentry()
    app = FastAPI(title="Ashwas backend", version="0.1.0", lifespan=lifespan,
                  docs_url="/docs" if config.SANDBOX else None, redoc_url=None, openapi_url="/openapi.json" if config.SANDBOX else None)
    app.add_middleware(CORSMiddleware, allow_origins=[config.SITE_URL], allow_credentials=True,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    @app.middleware("http")
    async def body_limit_and_request_id(request: Request, call_next):
        rid = request.headers.get("x-request-id", "")[:64] or secrets.token_hex(8)
        request_id.set(rid)
        if int(request.headers.get("content-length") or 0) > MAX_BODY:
            response = JSONResponse({"detail": "Request too large."}, status_code=413)
        else:
            response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        log.exception("unhandled error on %s %s", request.method, request.url.path)  # details stay in the server log
        return JSONResponse({"detail": "Something went wrong. Please try again."}, status_code=500)

    app.include_router(router)
    if config.SANDBOX:
        app.include_router(demo)
    return app


app = create_app()
