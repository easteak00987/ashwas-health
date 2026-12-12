"""Referral directory (SAMPLE DATA): nearest facility for a village doctor's union."""
import json
from functools import lru_cache

from app.config import DATA_DIR


@lru_cache
def data() -> dict:
    return json.loads((DATA_DIR / "facilities.json").read_text(encoding="utf-8"))


def facilities() -> list[dict]:
    return data()["facilities"]


def nearest(union: str | None) -> dict:
    d = data()
    fid = d["union_to_facility"].get((union or "").strip().title(), d["default"])
    return next(f for f in d["facilities"] if f["id"] == fid)
