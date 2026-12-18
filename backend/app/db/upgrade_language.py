"""Upgrade one private Supabase schema after backup. Defaults to a read-only check."""
import argparse

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine

from app import config
from app.db.supabase import connection_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", choices=["ashwas", "ashwas_carrier", "ashwas_production"])
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    schema = args.schema
    role = schema + "_app"
    with create_engine(connection_url(config.ROOT), hide_parameters=True).begin() as conn:
        run = conn.exec_driver_sql
        if not args.apply:
            run("SET TRANSACTION READ ONLY")
        run("SET LOCAL lock_timeout = '5s'")
        run(f"SET LOCAL search_path TO {schema}")
        if run("SELECT current_schema()").scalar() != schema or not conn.connection.driver_connection.pgconn.ssl_in_use:
            raise RuntimeError("Wrong schema or TLS unavailable")
        conn.dialect.default_schema_name = schema
        revision = run("SELECT version_num FROM alembic_version" + (" FOR UPDATE" if args.apply else "")).scalar_one()
        if revision not in ("ae912bf82e10", "b5e1c2d3a4f6"):
            raise RuntimeError("Unexpected migration history")
        print(schema, revision)
        if not args.apply:
            return
        cfg = Config(str(config.BACKEND_DIR / "alembic.ini"))
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "b5e1c2d3a4f6")
        run("REVOKE ALL ON language_prefs FROM PUBLIC, anon, authenticated, service_role")
        run(f"GRANT SELECT, INSERT, UPDATE, DELETE ON language_prefs TO {role}")
        run("SELECT phone, lang FROM language_prefs LIMIT 0")


if __name__ == "__main__":
    main()
