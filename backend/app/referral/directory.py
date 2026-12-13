"""Referral directory: the Upazila Health Complex for a village doctor's union and upazila, from config.FACILITIES_FILE.

It never guesses. Union names repeat across Bangladesh, so a union alone places a village doctor only when it is
unique; otherwise the upazila decides. A place it cannot pin down gets no hospital, and the SMS tells them to go to
the nearest Upazila Health Complex and call 999, rather than naming a hospital in another district.
"""
import json
import re
from collections import defaultdict
from functools import lru_cache

from app import config
from app.config import DATA_DIR

NEAREST = "nikotsto Upazila Health Complex"
UHC = "Upazila Health Complex"
Place = tuple[str, str]  # (upazila, district), normalised


@lru_cache
def data() -> dict:
    return json.loads((DATA_DIR / config.FACILITIES_FILE).read_text(encoding="utf-8"))


def facilities() -> list[dict]:
    return data()["facilities"]


def _key(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def _names(name: str) -> set[str]:
    """A registry name such as "Dharmapur (Pananagar)" is known by either name, and by both together."""
    return {_key(name)} | {_key(p) for p in re.split(r"[()]", name) if p.strip()}


@lru_cache
def _index() -> tuple[dict[str, set[Place]], dict[str, set[Place]], dict[Place, str]]:
    unions: dict[str, set[Place]] = defaultdict(set)
    upazilas: dict[str, set[Place]] = defaultdict(set)
    uhc: dict[Place, str] = {}
    for f in facilities():
        if f["type"] == UHC and f["upazila"]:
            place = (_key(f["upazila"]), _key(f["district"]))
            uhc.setdefault(place, f["id"])
            # the facility name can spell the upazila differently ("Bagmara" UHC in upazila "Baghmara")
            for n in _names(f["upazila"]) | _names(f["name"].replace(UHC, "")):
                upazilas[n].add(place)
    for union, upazila, district in data()["unions"]:
        for n in _names(union):
            unions[n].add((_key(upazila), _key(district)))
    return unions, upazilas, uhc


def locate(union: str | None, upazila: str | None = None) -> Place | None:
    """The one (upazila, district) these names point to, or None when unknown or ambiguous."""
    unions, upazilas, _ = _index()
    by_union = unions.get(_key(union), set()) if union else set()
    if upazila:
        by_upazila = upazilas.get(_key(upazila), set())
        found = by_union & by_upazila if by_union else by_upazila  # a mistyped union: the upazila alone decides
    else:
        # alone, the name may be a union here or an upazila there ("Kaliganj"): all of them must agree
        found = by_union | upazilas.get(_key(union), set())
    return next(iter(found)) if len(found) == 1 else None


def nearest(union: str | None, upazila: str | None = None) -> dict | None:
    """The Upazila Health Complex for this place, or None: then the SMS names no hospital."""
    place = locate(union, upazila)
    fid = _index()[2].get(place) if place else None
    return next((f for f in facilities() if f["id"] == fid), None)


def split_place(words: list[str]) -> tuple[list[str], str, str]:
    """Split "REG <name> <union> [<upazila>]" words into (name words, union, upazila), using the place list.

    Names and unions can both be several words, so the longest ending that names a real place wins. If none does,
    the last word is taken as the union, as before, and the place stays unresolved."""
    unions, upazilas, _ = _index()
    best = None
    for n_up in range(0, 4):
        for n_un in range(1, 4):
            if n_up + n_un >= len(words):
                continue
            union = " ".join(words[len(words) - n_up - n_un:len(words) - n_up])
            upazila = " ".join(words[len(words) - n_up:]) if n_up else ""
            named = _key(union) in unions or (not n_up and _key(union) in upazilas)  # not a word of the person's name
            if named and locate(union, upazila) and (best is None or n_up + n_un > best[0]):
                best = (n_up + n_un, union, upazila)
    if best:
        return words[:len(words) - best[0]], best[1], best[2]
    return words[:-1], words[-1], ""


def label(f: dict | None) -> str:
    """Where to go, for an SMS: name and phone, the name alone when the registry lists no phone, or the nearest UHC."""
    if not f:
        return NEAREST
    return f"{f['name']} {f['phone']}" if f.get("phone") else f["name"]
