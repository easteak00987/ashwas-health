from sqlalchemy import func, select

from app.db.models import Facility, User, VillageDoctor
from app.db.session import session
from app.referral.directory import nearest


def test_seed(fresh_db):
    with session() as s:
        assert s.scalar(select(func.count()).select_from(User).where(User.role == "doctor")) == 2
        assert s.scalar(select(func.count()).select_from(Facility)) >= 5
        assert s.scalar(select(VillageDoctor.code)) == "VD-001"


def test_nearest_facility():
    assert nearest("kumarpur")["id"] == "F-UHC-01"
    assert nearest("nowhere")["type"] == "District Hospital"
