"""Production referral list (data/facilities.json, all of Bangladesh from the DGHS registry)."""
import json
import re
from collections import Counter

import pytest

from app import config
from app.config import DATA_DIR
from app.referral import directory

DATA = json.loads((DATA_DIR / "facilities.json").read_text(encoding="utf-8"))


@pytest.fixture
def production_list(monkeypatch):
    monkeypatch.setattr(config, "FACILITIES_FILE", "facilities.json")
    directory.data.cache_clear()
    directory._index.cache_clear()
    yield directory
    directory.data.cache_clear()
    directory._index.cache_clear()


def test_every_facility_is_sourced_and_no_phone_is_made_up():
    assert DATA["facilities"]
    for f in DATA["facilities"]:
        assert f["name"] and f["type"] and f["division"] and f["district"]
        assert f["source_url"].startswith("https://hrm.dghs.gov.bd/public/facility-registry/facilities/")
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", f["checked"])
        assert f["phone"] == "" or re.fullmatch(r"0\d{8,10}", f["phone"])  # mobile or landline; empty when none listed
        assert f["type"] in {"Upazila Health Complex", "District/General Hospital", "Medical College Hospital"}


def test_the_whole_country_is_covered():
    assert len({f["division"] for f in DATA["facilities"]}) == 8
    assert len({f["district"] for f in DATA["facilities"]}) == 64
    assert "default" not in DATA  # no hospital stands in for a place we cannot find


def test_every_union_points_at_an_upazila_health_complex():
    uhc = {(f["upazila"], f["district"]) for f in DATA["facilities"] if f["type"] == "Upazila Health Complex"}
    assert all((up, d) in uhc for _, up, d in DATA["unions"])


def test_fictional_sandbox_facilities_stay_out_of_production():
    prod = (DATA_DIR / "facilities.json").read_text(encoding="utf-8")
    sandbox = json.loads((DATA_DIR / "facilities.sandbox.json").read_text(encoding="utf-8"))
    for f in sandbox["facilities"]:
        assert f["name"] not in prod


def test_real_unions(production_list):
    assert production_list.nearest("Bajubagha", "Bagha")["name"] == "Bagha Upazila Health Complex"
    repeated = [u for u, n in Counter(u for u, _, _ in DATA["unions"]).items() if n > 1]
    assert repeated  # union names do repeat across the country...
    assert production_list.nearest(repeated[0]) is None  # ...so a repeated one alone never picks a hospital
    assert production_list.nearest("Kaliganj") is None  # a union in Kurigram and an upazila in several districts


def test_reply_leaves_out_a_missing_phone():
    assert directory.label({"name": "X Hospital", "phone": ""}) == "X Hospital"
    assert directory.label({"name": "X Hospital", "phone": "01700000000"}) == "X Hospital 01700000000"


def test_sandbox_uses_the_fictional_list():
    assert config.FACILITIES_FILE == "facilities.sandbox.json"
