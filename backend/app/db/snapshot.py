"""Local, encrypted data-only snapshots of the private Ashwas schema."""
import argparse
import base64
from datetime import datetime, timezone, timedelta
import gzip
import io
import json
import os
from pathlib import Path
import sys

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import inspect

from app import config
from app.db.session import engine

SCHEMA = "ashwas_production" if not config.SANDBOX else ("ashwas_carrier" if config.APPLINK_TESTING else "ashwas")
DEST = config.BACKEND_DIR / "backups" / ("daily" if SCHEMA == "ashwas" else SCHEMA)
HEADER = b"ashwas-data-v1"


def encrypt(data, key):
    nonce = os.urandom(12)
    return HEADER + nonce + AESGCM(key).encrypt(nonce, gzip.compress(data), HEADER)


def decrypt(blob, key):
    if not blob.startswith(HEADER):
        raise ValueError("Unsupported snapshot")
    body = blob[len(HEADER):]
    return gzip.decompress(AESGCM(key).decrypt(body[:12], body[12:], HEADER))


def snapshot():
    with engine.connect() as conn:
        conn.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        raw = conn.connection.driver_connection
        if not raw.pgconn.ssl_in_use or conn.exec_driver_sql("select current_schema()").scalar() != SCHEMA:
            raise RuntimeError("Expected private TLS database")
        conn.exec_driver_sql("SET LOCAL row_security = off")
        inspector = inspect(conn)
        tables = inspector.get_sorted_table_and_fkc_names(schema=SCHEMA)
        quote = conn.dialect.identifier_preparer.quote_identifier
        buf = io.BytesIO()
        buf.write(f"BEGIN;\nSET LOCAL search_path = {SCHEMA};\nSET LOCAL DateStyle = 'ISO';\n".encode())
        counts = {}
        with raw.cursor() as cur:
            for name, cycles in tables:
                if name == "alembic_version":  # Provided by migrations on the recovery target
                    continue
                if name is None:
                    if cycles:
                        raise ValueError("Cyclic dependencies")
                    continue
                table = SCHEMA + "." + quote(name)
                columns = ", ".join(quote(c["name"]) for c in inspector.get_columns(name, schema=SCHEMA))
                target = f"{table} ({columns})"
                buf.write(f"COPY {target} FROM stdin;\n".encode())
                with cur.copy(f"COPY {target} TO STDOUT") as stream:
                    for block in stream:
                        buf.write(block)
                counts[name] = cur.rowcount
                buf.write(b"\\.\n")
            if not {"users", "patients", "audit_log"} <= counts.keys():
                raise ValueError("Incomplete schema")
            cur.execute("SELECT sequencename, last_value FROM pg_sequences WHERE schemaname=%s", (SCHEMA,))
            for name, value in cur.fetchall():
                if value is not None:
                    seq = quote(name).replace("'", "''")
                    buf.write(f"SELECT setval('{SCHEMA}.{seq}', {int(value)}, true);\n".encode())
            buf.write(b"COMMIT;\n")
        return buf.getvalue(), counts


def drill(data, counts):
    # Load into temporary copies only. Never execute recovery SQL on the source.
    stream = io.BytesIO(data)
    checked = {}
    with engine.connect() as conn, conn.connection.driver_connection.cursor() as cur:
        for line in stream:
            if not line.startswith(b"COPY "):
                continue
            table = line.decode().split(" ", 2)[1]
            name = table.split(".", 1)[1].strip('"')
            cur.execute(f"CREATE TEMP TABLE recovery_test (LIKE {table}) ON COMMIT DROP")
            with cur.copy("COPY pg_temp.recovery_test FROM STDIN") as copy:
                for row in stream:
                    if row == b"\\.\n":
                        break
                    copy.write(row)
            cur.execute("SELECT count(*) FROM pg_temp.recovery_test")
            checked[name] = cur.fetchone()[0]
            cur.execute("DROP TABLE pg_temp.recovery_test")
    if checked != counts:
        raise ValueError("Row count mismatch")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--drill", action="store_true")
    parser.add_argument("--export", type=Path, help="Decrypt to stdout for psql on an empty migrated clone")
    args = parser.parse_args()
    key = base64.b64decode(os.environ["ASHWAS_BACKUP_KEY"], validate=True)
    if args.export:
        if sys.stdout.isatty():
            raise ValueError("Refusing terminal output")
        sys.stdout.buffer.write(decrypt(args.export.read_bytes(), key))
        return
    DEST.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    path = DEST / now.strftime("ashwas-%Y%m%dT%H%M%S%fZ.enc")
    data, counts = snapshot()
    tmp = path.with_suffix(".partial")
    tmp.write_bytes(encrypt(data, key))
    recovered = decrypt(tmp.read_bytes(), key)
    if recovered != data:
        raise ValueError("Readback mismatch")
    tmp.replace(path)
    if args.drill:
        drill(recovered, counts)
    for old in sorted(DEST.glob("ashwas-*.enc"))[:-7]:
        if old.stat().st_mtime < (now - timedelta(days=30)).timestamp():
            old.unlink()
    print(json.dumps(dict(file=path.name, tables=len(counts), rows=sum(counts.values()), drill=args.drill)))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(f"Snapshot failed: {type(exc).__name__}")
