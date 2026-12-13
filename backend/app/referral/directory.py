"""Referral directory: nearest facility for a village doctor's union, from the file config.FACILITIES_FILE names."""
import json
import re
from functools import lru_cache

from app import config
from app.config import DATA_DIR


@lru_cache
def data() -> dict:
    return json.loads((DATA_DIR / config.FACILITIES_FILE).read_text(encoding="utf-8"))


def facilities() -> list[dict]:
    return data()["facilities"]


@lru_cache
def _names() -> dict[str, str]:
    """Union name -> facility id. A registry name such as "Dharmapur (Pananagar)" matches either name."""
    out: dict[str, str] = {}
    for name, fid in data()["union_to_facility"].items():
        out.setdefault(name.strip().title(), fid)
        for part in re.split(r"\s*[()]\s*", name):
            if part.strip():
                out.setdefault(part.strip().title(), fid)
    return out


def nearest(union: str | None) -> dict:
    d = data()
    fid = _names().get((union or "").strip().title(), d["default"])
    return next(f for f in d["facilities"] if f["id"] == fid)


def label(f: dict) -> str:
    """Name and phone for an SMS; the phone is left out when the registry lists none."""
    return f"{f['name']} {f['phone']}" if f.get("phone") else f["name"]
