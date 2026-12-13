"""Production referral list (data/facilities.json, from the DGHS registry) and the lookup that uses it."""
import json
import re

import pytest

from app import config
from app.config import DATA_DIR
from app.referral import directory


@pytest.fixture
def production_list(monkeypatch):
    monkeypatch.setattr(config, "FACILITIES_FILE", "facilities.json")
    directory.data.cache_clear()
    directory._names.cache_clear()
    yield directory
    directory.data.cache_clear()
    directory._names.cache_clear()


def test_every_facility_is_sourced_and_no_phone_is_made_up():
    d = json.loads((DATA_DIR / "facilities.json").read_text(encoding="utf-8"))
    assert d["facilities"]
    for f in d["facilities"]:
        assert f["name"] and f["type"] and f["division"] and f["district"]
        assert f["source_url"].startswith("https://hrm.dghs.gov.bd/public/facility-registry/facilities/")
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", f["checked"])
        assert f["phone"] == "" or re.fullmatch(r"01[3-9]\d{8}", f["phone"])  # empty when the registry lists none
        assert f["type"] in {"Upazila Health Complex", "District/General Hospital", "Medical College Hospital"}
    ids = {f["id"] for f in d["facilities"]}
    assert d["default"] in ids and set(d["union_to_facility"].values()) <= ids


def test_fictional_sandbox_facilities_stay_out_of_production():
    prod = (DATA_DIR / "facilities.json").read_text(encoding="utf-8")
    sandbox = json.loads((DATA_DIR / "facilities.sandbox.json").read_text(encoding="utf-8"))
    for f in sandbox["facilities"]:
        assert f["name"] not in prod


def test_union_finds_its_upazila_health_complex(production_list):
    assert production_list.nearest("bajubagha")["name"] == "Bagha Upazila Health Complex"
    # a registry name with a second name in brackets matches either one
    both = [production_list.nearest(n)["id"] for n in ("Dharmapur", "Pananagar", "Dharmapur (Pananagar)")]
    assert len(set(both)) == 1


def test_unknown_union_goes_to_the_default_hospital_with_a_phone(production_list):
    f = production_list.nearest("Nowhere")
    assert f["id"] == production_list.data()["default"] and f["phone"]


def test_reply_leaves_out_a_missing_phone():
    assert directory.label({"name": "X Hospital", "phone": ""}) == "X Hospital"
    assert directory.label({"name": "X Hospital", "phone": "01700000000"}) == "X Hospital 01700000000"


def test_sandbox_uses_the_fictional_list():
    assert config.FACILITIES_FILE == "facilities.sandbox.json"
