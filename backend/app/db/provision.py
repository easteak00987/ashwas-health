"""Provision clean Supabase schemas once, without changing any existing role or table."""
import base64
import os
import secrets
import sys

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url

from app import config
from app.db.supabase import connection_url


def provision(stage):
    if stage not in ("carrier", "production"):
        raise ValueError("Invalid environment")
    schema = "ashwas_" + stage
    role = schema + "_app"
    admin = make_url(connection_url(config.ROOT))
    password = secrets.token_hex(32)
    url = admin.set(username=role + "." + admin.username.split(".")[1], password=password)
    path = config.ROOT / (".env." + stage)
    with create_engine(admin, hide_parameters=True).begin() as conn:
        run = conn.exec_driver_sql
        run(f"CREATE SCHEMA {schema}")
        run(f"REVOKE ALL ON SCHEMA {schema} FROM PUBLIC, anon, authenticated, service_role")
        run(f"SET LOCAL search_path TO {schema}")
        # SQLAlchemy reflection must use the new schema for Alembic.
        conn.dialect.default_schema_name = schema
        cfg = Config(str(config.BACKEND_DIR / "alembic.ini"))
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        verifier = conn.connection.driver_connection.pgconn.encrypt_password(
            password.encode(), role.encode(), b"scram-sha-256").decode()
        run(f"CREATE ROLE {role} LOGIN NOINHERIT PASSWORD '{verifier}'")
        run(f"ALTER ROLE {role} SET search_path TO {schema}")
        run(f"GRANT USAGE ON SCHEMA {schema} TO {role}")
        run(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {schema} TO {role}")
        run(f"REVOKE INSERT, UPDATE, DELETE ON {schema}.alembic_version FROM {role}")
        run(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO {role}")
        if run("SELECT count(*) FROM users").scalar():
            raise RuntimeError("Unexpected users")
        with path.open("x", encoding="utf-8") as out:
            print("DATABASE_URL=" + url.render_as_string(hide_password=False), file=out)
            for name, size in (("FIELD", 64), ("BACKUP", 32)):
                print(f"ASHWAS_{name}_KEY=" + base64.b64encode(os.urandom(size)).decode(), file=out)
            print("APP_ENV=" + ("sandbox" if stage == "carrier" else stage), file=out)
            print("APPLINK_TESTING=" + str(stage == "carrier").lower(), file=out)
            print("DEMO_TIME_ACCELERATION=false", file=out)
    print(schema, "migrated")


if __name__ == "__main__":
    try:
        provision(sys.argv[1])
    except Exception as exc:
        import traceback
        print(type(exc).__name__, getattr(getattr(exc, "orig", None), "sqlstate", ""),
              [(f.name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)][:6])
        sys.exit(1)
