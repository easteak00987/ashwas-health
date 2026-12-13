"""`python -m app.db.seed`: wipe the sandbox database and load sandbox data. Refuses outside the sandbox."""
from sqlalchemy import inspect, select

from app import clock, config
from app.db.models import Base, Subscription, User, VillageDoctor
from app.db.session import engine, session

DEMO = {
    "village_doctor": {"code": "VD-001", "name": "Rafiq Mia", "phone": "01710000001", "union": "Kumarpur", "upazila": "Kumarpur"},
    "patient": {"name": "Rahima Begum", "phone": "01710000002"},
    "family": {"name": "Karim", "phone": "01710000003"},
}
# Sandbox accounts: clearly not real people and no real BMDC numbers.
SANDBOX_USERS = [
    {"role": "admin", "name": "Sandbox Admin", "phone": "01710000090"},
    {"role": "doctor", "name": "Sandbox Doctor 1", "phone": "01710000091", "bmdc": "SANDBOX-1"},
    {"role": "doctor", "name": "Sandbox Doctor 2", "phone": "01710000092", "bmdc": "SANDBOX-2"},
]


def has_real_data() -> bool:
    if not inspect(engine).has_table("users"):
        return False
    with session() as s:
        return s.scalar(select(User.id).where(User.is_sandbox.is_(False)).limit(1)) is not None


def seed() -> None:
    if engine.dialect.name != "sqlite":
        raise RuntimeError("Database reset is restricted to local SQLite.")
    if not config.SANDBOX:
        raise RuntimeError("seeding wipes the database: it runs only with APP_ENV=sandbox")
    if has_real_data():
        raise RuntimeError("this database holds non-sandbox accounts; refusing to wipe it")
    clock.reset()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with session() as s:
        s.add_all(User(status="approved", is_sandbox=True, **u) for u in SANDBOX_USERS)
        s.add(VillageDoctor(**DEMO["village_doctor"]))
        s.add(Subscription(phone=DEMO["village_doctor"]["phone"], kind="village_doctor"))
        s.commit()


if __name__ == "__main__":
    seed()
    print("Seeded the sandbox database.")
