"""Referral directory: nearest facility for a village doctor's union, from the file config.FACILITIES_FILE names."""
import json
from functools import lru_cache

from app import config
from app.config import DATA_DIR


@lru_cache
def data() -> dict:
    return json.loads((DATA_DIR / config.FACILITIES_FILE).read_text(encoding="utf-8"))


def facilities() -> list[dict]:
    return data()["facilities"]


def nearest(union: str | None) -> dict:
    d = data()
    fid = d["union_to_facility"].get((union or "").strip().title(), d["default"])
    return next(f for f in d["facilities"] if f["id"] == fid)
