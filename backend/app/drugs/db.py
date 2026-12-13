"""Brand -> generic drug database. The database, not the AI, decides what a brand name means."""
import csv
import re
from dataclasses import dataclass
from functools import lru_cache

from rapidfuzz import fuzz, process

from app.config import DATA_DIR

MATCH_THRESHOLD = 85  # shortcut: fixed fuzzy cut-off, tune once real village-doctor messages exist


@dataclass(frozen=True)
class Drug:
    brand: str
    generic: str
    strength: str
    form: str
    company: str
    aware_class: str
    verified: bool
    source: str = ""  # where the brand -> generic mapping was checked (DGDA), empty if not yet
    checked: str = ""
    dar_no: str = ""  # DGDA registration number

    @property
    def mg_per_unit(self) -> float | None:
        """mg per tablet/capsule, or mg per ml for liquids."""
        m = re.match(r"([\d.]+)\s*mg(?:/([\d.]+)\s*ml)?", self.strength)
        if not m:
            return None
        return float(m.group(1)) / float(m.group(2) or 1)

    @property
    def liquid(self) -> bool:
        return "/" in self.strength and "ml" in self.strength


@lru_cache
def all_drugs() -> list[Drug]:
    with open(DATA_DIR / "drugs.csv", newline="", encoding="utf-8") as f:
        return [Drug(**{**r, "verified": r["verified"] == "true"}) for r in csv.DictReader(f)]


@lru_cache
def _names() -> dict[str, str]:
    """lowercase brand or generic name -> canonical generic."""
    names = {}
    for d in all_drugs():
        names[d.brand.lower()] = d.generic
        names[d.generic.lower()] = d.generic
    return names


def generic_names() -> set[str]:
    return {d.generic for d in all_drugs()}


def brand_names() -> set[str]:
    return {d.brand for d in all_drugs()}


def match(raw: str) -> tuple[str, str] | None:
    """Return (matched name, generic) for a raw token like 'zimax' or 'napaa', or None."""
    token = raw.strip().lower()
    if not token:
        return None
    names = _names()
    if token in names:
        return token, names[token]
    if len(token) < 4:  # short tokens fuzz-match too easily ("ace" vs "aceta...")
        return None
    hit = process.extractOne(token, names.keys(), scorer=fuzz.ratio, score_cutoff=MATCH_THRESHOLD)
    return (hit[0], names[hit[0]]) if hit else None


def find(generic: str, brand: str | None = None, form: str | None = None) -> Drug | None:
    """Best database row for a generic, preferring the given brand and form."""
    rows = [d for d in all_drugs() if d.generic == generic]
    if brand:
        rows = [d for d in rows if d.brand.lower() == brand.lower()] or rows
    if form:
        liquid = form in ("syrup", "suspension", "drop", "liquid")
        rows = [d for d in rows if d.liquid == liquid] or rows
    return rows[0] if rows else None


def aware_class(generic: str) -> str:
    d = find(generic)
    return d.aware_class if d else ""
