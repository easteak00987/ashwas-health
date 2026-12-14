"""Run once from backend to add the callback receipt table on pre-existing private schemas."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from app.db.supabase import connection_url


def main():
    engine = create_engine(connection_url(Path("..")), hide_parameters=True)
    with engine.begin() as conn:
        run = conn.exec_driver_sql
        for schema, role in [("ashwas", "ashwas_app"), ("ashwas_carrier", "ashwas_carrier_app"),
                             ("ashwas_production", "ashwas_production_app")]:
            run(f"SET LOCAL search_path TO {schema}")
            conn.dialect.default_schema_name = schema
            if run("select current_schema()").scalar() != schema:
                raise RuntimeError("Missing schema")
            if run("select version_num from alembic_version").scalar() not in ("7c280abb21da", "ae912bf82e10"):
                raise RuntimeError("Unexpected revision")
            cfg = Config("alembic.ini")
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "ae912bf82e10")
            run(f"REVOKE ALL ON {schema}.inbound_receipts FROM PUBLIC, anon, authenticated, service_role")
            run(f"GRANT INSERT, SELECT ON {schema}.inbound_receipts TO {role}")
            print(schema, run("select version_num from alembic_version").scalar())


if __name__ == "__main__":
    main()
