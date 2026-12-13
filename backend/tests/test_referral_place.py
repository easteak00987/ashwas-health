"""Referral lookup never guesses: union names repeat across Bangladesh, and an unknown place names no hospital."""
import json

import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.referral import directory
from tests.conftest import sign_in

PLACES = {
    "facilities": [
        {"id": "U-BAGHA", "name": "Bagha Upazila Health Complex", "type": "Upazila Health Complex", "upazila": "Bagha", "district": "Rajshahi", "phone": "01700000001"},
        {"id": "U-MOHAN", "name": "Mohanpur Upazila Health Complex", "type": "Upazila Health Complex", "upazila": "Mohanpur", "district": "Rajshahi", "phone": ""},
        {"id": "U-SREE", "name": "Sreepur Upazila Health Complex", "type": "Upazila Health Complex", "upazila": "Sreepur", "district": "Gazipur", "phone": "01700000003"},
        {"id": "D-RAJ", "name": "Rajshahi Sadar Hospital", "type": "District/General Hospital", "upazila": "", "district": "Rajshahi", "phone": ""},
    ],
    "unions": [["Shibpur", "Bagha", "Rajshahi"], ["Shibpur", "Mohanpur", "Rajshahi"], ["Bajubagha", "Bagha", "Rajshahi"],
               ["Dharmapur (Pananagar)", "Mohanpur", "Rajshahi"], ["Kaliganj", "Sreepur", "Gazipur"], ["Sreepur", "Bagha", "Rajshahi"]],
}


@pytest.fixture
def places(tmp_path, monkeypatch):
    (tmp_path / "places.json").write_text(json.dumps(PLACES), encoding="utf-8")
    monkeypatch.setattr(directory, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "FACILITIES_FILE", "places.json")
    directory.data.cache_clear()
    directory._index.cache_clear()
    yield directory
    directory.data.cache_clear()
    directory._index.cache_clear()


def test_a_unique_union_finds_its_upazila_health_complex(places):
    assert places.nearest("bajubagha")["id"] == "U-BAGHA"
    assert places.nearest("Kaliganj")["id"] == "U-SREE"


def test_a_repeated_union_needs_the_upazila(places):
    assert places.nearest("Shibpur") is None
    assert places.nearest("Shibpur", "Mohanpur")["id"] == "U-MOHAN"
    assert places.nearest("Shibpur", "Bagha")["id"] == "U-BAGHA"
    # a union in one place that is an upazila elsewhere is ambiguous on its own
    assert places.nearest("Sreepur") is None
    assert places.nearest("Sreepur", "Bagha")["id"] == "U-BAGHA"


def test_upazila_in_the_union_slot_and_bracketed_names(places):
    assert places.nearest("Mohanpur")["id"] == "U-MOHAN"
    assert {places.nearest(n)["id"] for n in ("Dharmapur", "Pananagar", "Dharmapur (Pananagar)")} == {"U-MOHAN"}


def test_unknown_place_names_no_hospital(places):
    assert places.nearest("Nowhere") is None
    assert places.nearest("Shibpur", "Sreepur") is None  # no Shibpur in Sreepur: not a guess at either
    assert places.label(None) == "nikotsto Upazila Health Complex"
    assert places.label(places.nearest("Mohanpur")) == "Mohanpur Upazila Health Complex"  # no phone listed


def test_registration_words_split_into_name_union_upazila(places):
    assert places.split_place("Rafiq Mia Shibpur Mohanpur".split()) == (["Rafiq", "Mia"], "Shibpur", "Mohanpur")
    assert places.split_place("Rafiq Bajubagha".split()) == (["Rafiq"], "Bajubagha", "")
    assert places.split_place("Rafiq Mia Nowhere".split()) == (["Rafiq", "Mia"], "Nowhere", "")


@pytest.fixture
def api(fresh_db):
    with TestClient(app, base_url="https://testserver") as c:
        yield sign_in(c)


def inbox(api, phone):
    return [m["text"] for m in api.get("/demo/outbox", params={"phone": phone}).json()]


def test_red_for_an_unplaced_village_doctor_says_nearest_uhc(api):
    vd = "01710000077"
    api.post("/applink/sms/receive", json={"from": vd, "text": "REG Karim Nowhere"})
    assert "chinte parini" in inbox(api, vd)[-1]
    api.post("/applink/sms/receive", json={"from": vd, "text": "chele 2 bochor khichuni, kichu khete parche na"})
    red = next(t for t in inbox(api, vd) if "RED!" in t)
    assert "nikotsto Upazila Health Complex" in red and "999" in red
    assert "Kumarpur" not in red and "District Hospital" not in red
    case = api.get("/cases").json()[0]
    assert api.get(f"/cases/{case['id']}").json()["facility"] is None


def test_registering_again_fixes_the_place(api):
    vd = "01710000078"
    api.post("/applink/sms/receive", json={"from": vd, "text": "REG Karim Nowhere"})
    api.post("/applink/sms/receive", json={"from": vd, "text": "REG Karim Kumarpur Kumarpur"})
    assert "Thikana update holo" in inbox(api, vd)[-1] and "chinte parini" not in inbox(api, vd)[-1]
    api.post("/applink/sms/receive", json={"from": vd, "text": "chele 2 bochor khichuni, kichu khete parche na"})
    assert "Kumarpur Upazila Health Complex" in next(t for t in inbox(api, vd) if "RED!" in t)
