"""`python -m app.db.seed`: wipe the demo database and load seed data."""
from app import clock
from app.db.models import Base, Doctor, Facility, Subscription, VillageDoctor
from app.db.session import engine, session
from app.referral.directory import facilities

DEMO = {
    "village_doctor": {"code": "VD-001", "name": "Rafiq Mia", "phone": "01710000001", "union": "Kumarpur"},
    "patient": {"name": "Rahima Begum", "phone": "01710000002"},
    "family": {"name": "Karim", "phone": "01710000003"},
}


def seed() -> None:
    clock.reset()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with session() as s:
        s.add_all(Facility(**f) for f in facilities())
        s.add_all([
            Doctor(name="Dr. Nusrat Jahan (Demo doctor)", bmdc="A-00000-DEMO"),
            Doctor(name="Dr. Tanvir Hasan (Demo doctor)", bmdc="A-00001-DEMO"),
        ])
        s.add(VillageDoctor(**DEMO["village_doctor"]))
        s.add(Subscription(phone=DEMO["village_doctor"]["phone"], kind="village_doctor"))
        s.commit()


if __name__ == "__main__":
    seed()
    print("Seeded demo database.")
