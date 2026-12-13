"""DGDA-sourced brand list: provenance on every verified row, and no change to matching or dose behaviour."""
import re
import sys
from pathlib import Path

from app.drugs import db

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from add_dgda_brands import vocabulary  # noqa: E402


def test_verified_rows_carry_their_dgda_source():
    for d in db.all_drugs():
        if d.verified:
            assert d.source.startswith("http") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.checked) and d.dar_no


def test_no_brand_means_two_generics():
    seen = {}
    for d in db.all_drugs():
        assert seen.setdefault(d.brand.lower(), d.generic) == d.generic, d.brand


ORIGINAL_ROWS = 57  # the hand-made list before the DGDA brands were appended


def test_extractor_words_never_match_an_added_brand():
    original = {d.brand.lower() for d in db.all_drugs()[:ORIGINAL_ROWS]} | db.generic_names()
    hits = {w: db.match(w) for w in vocabulary() if len(w) >= 4 and w not in db._names()}
    assert not {w: h for w, h in hits.items() if h and h[0] not in original}


def test_first_row_per_generic_is_unchanged():
    # dose maths uses the first row for a generic; the DGDA rows are appended after the original list
    for generic, brand, strength in [("paracetamol", "Napa", "500mg"), ("amoxicillin", "Moxacil", "500mg"),
                                     ("azithromycin", "Zimax", "500mg"), ("metformin", "Comet", "500mg")]:
        d = db.find(generic)
        assert (d.brand, d.strength) == (brand, strength)
    assert db.find("paracetamol", "Napa", "syrup").strength == "120mg/5ml"


def test_new_brands_are_recognised():
    new = [d for d in db.all_drugs() if d.dar_no and d.brand.lower() not in {"napa", "ace", "zimax"}]
    assert len(new) > 100
    assert db.match(new[0].brand.lower())[1] == new[0].generic
