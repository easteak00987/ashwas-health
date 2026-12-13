"""Build data/facilities.json for all of Bangladesh from the DGHS public facility registry (hrm.dghs.gov.bd).

Fetches only the public registry's own JSON (what its public page loads), one request every few seconds:
one request for every Upazila Health Complex, district/general hospital and medical college hospital, then one
per upazila for its union list. Each union is stored with its upazila and district, because union names repeat
across the country. Missing phones stay empty: never guessed.

    uv run python scripts/fetch_facilities.py              # whole country (about 450 requests, ~30 min)
    uv run python scripts/fetch_facilities.py --district Rajshahi
"""
import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

BASE = "https://hrm.dghs.gov.bd"
TYPES = {"29": "Upazila Health Complex", "28": "District/General Hospital", "5": "Medical College Hospital"}
DELAY = 4  # seconds between requests


def get(path: str, params: list[tuple[str, str]]) -> dict:
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Ashwas facility list builder", "X-Requested-With": "XMLHttpRequest"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                out = json.load(r)
            time.sleep(DELAY)
            return out
        except OSError:
            time.sleep(DELAY * (attempt + 2))
    raise RuntimeError(f"registry did not answer: {url}")


def phone(v) -> str:
    """The registry's phone field as dialable digits: spaces and dashes dropped, +880 written as 0.
    Mobiles (01...) and landlines (0...) are kept; anything else (an email typed into the field) becomes empty."""
    digits = re.sub(r"[\s\-()]", "", v or "")
    digits = re.sub(r"^\+?880", "0", digits)
    return digits if re.fullmatch(r"0\d{8,10}", digits) else ""


def text(v) -> str:
    return re.sub(r"<[^>]+>", "", v or "").strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--district", help="only this district, as the registry spells it")
    ap.add_argument("--out", default=str(Path(__file__).parent.parent / "data" / "facilities.json"))
    a = ap.parse_args()
    checked = date.today().isoformat()

    params = [("draw", "1"), ("start", "0"), ("length", "2000")] + [("facility_type_id[]", t) for t in TYPES]
    rows = [r for r in get("/public/facility-registry/facilities/datatable/json", params)["data"]
            if r["is_active"] == "Yes" and (not a.district or r["district_name"] == a.district)]

    facilities, unions = [], []
    uhcs = [r for r in rows if str(r["facility_type_id"]) == "29"]
    for r in rows:
        facilities.append({
            "id": f"DGHS-{r['code']}", "name": text(r["name"]), "name_bn": r["name_bn"], "type": r["facility_type_name"],
            "division": r["division_name"], "district": r["district_name"], "upazila": r["upazila_name"] or "",
            "phone": phone(r["mobile_1"]), "email": r["email_1"] or "",
            "source_url": f"{BASE}/public/facility-registry/facilities/{text(r['id'])}/profile", "checked": checked,
        })
    for i, r in enumerate(uhcs, 1):
        items = get("/public/unions/json", [("upazila_id", str(r["upazila_id"]))])["data"]["items"]
        for u in items:
            if not re.match(r"(urban\s+)?ward", u["name"], re.I):
                unions.append([u["name"].strip(), r["upazila_name"], r["district_name"]])
        if i % 25 == 0:
            print(f"{i}/{len(uhcs)} upazilas", flush=True)

    Path(a.out).write_text(json.dumps({
        "_notice": f"From the DGHS public facility registry ({BASE}/public/facility-registry), checked {checked}. "
                   "Phones are the registry's facility contacts; call each one to confirm before launch. Empty means none listed.",
        "facilities": facilities,
        "unions": unions,  # [union, upazila, district]: union names repeat, so a union alone may not place a village doctor
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(facilities)} facilities, {len(uhcs)} upazilas, {len(unions)} unions -> {a.out}")


if __name__ == "__main__":
    main()
