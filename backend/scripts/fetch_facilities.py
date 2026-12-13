"""Build data/facilities.json for one district from the DGHS public facility registry (hrm.dghs.gov.bd).

Fetches only the public registry's own JSON (what its public page loads), one request every few seconds.
Takes Upazila Health Complexes, district/general hospitals and medical college hospitals, plus each upazila's
union list so a village doctor's union finds its Upazila Health Complex. Missing phones stay empty: never guessed.

    uv run python scripts/fetch_facilities.py --division-id 3 --district Rajshahi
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
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    time.sleep(DELAY)
    return out


def text(v) -> str:
    return re.sub(r"<[^>]+>", "", v or "").strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--division-id", required=True, help="registry division id (Rajshahi = 3)")
    ap.add_argument("--district", required=True, help="district name as the registry spells it")
    ap.add_argument("--out", default=str(Path(__file__).parent.parent / "data" / "facilities.json"))
    a = ap.parse_args()
    checked = date.today().isoformat()

    params = [("draw", "1"), ("start", "0"), ("length", "100"), ("division_id[]", a.division_id)] + [("facility_type_id[]", t) for t in TYPES]
    rows = [r for r in get("/public/facility-registry/facilities/datatable/json", params)["data"]
            if r["district_name"] == a.district and r["is_active"] == "Yes"]

    facilities, union_to_facility = [], {}
    for r in rows:
        fid = f"DGHS-{r['code']}"
        facilities.append({
            "id": fid, "name": text(r["name"]), "name_bn": r["name_bn"], "type": r["facility_type_name"],
            "division": r["division_name"], "district": r["district_name"], "upazila": r["upazila_name"] or "",
            "phone": r["mobile_1"] or "", "email": r["email_1"] or "",
            "source_url": f"{BASE}/public/facility-registry/facilities/{text(r['id'])}/profile", "checked": checked,
        })
        if r["facility_type_id"] == 29 or str(r["facility_type_id"]) == "29":
            union_to_facility[r["upazila_name"].title()] = fid
            items = get("/public/unions/json", [("upazila_id", str(r["upazila_id"]))])["data"]["items"]
            for u in items:
                if not re.match(r"(urban\s+)?ward", u["name"], re.I):
                    union_to_facility.setdefault(u["name"].strip().title(), fid)

    tertiary = [f for f in facilities if f["type"] == "Medical College Hospital" and f["phone"]]
    default = (tertiary or [f for f in facilities if f["phone"]] or facilities)[0]["id"]
    Path(a.out).write_text(json.dumps({
        "_notice": f"From the DGHS public facility registry ({BASE}/public/facility-registry), checked {checked}. "
                   "Phones are the registry's facility contacts; call each one to confirm before launch. Empty means none listed.",
        "district": a.district, "default": default, "facilities": facilities, "union_to_facility": union_to_facility,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(facilities)} facilities, {len(union_to_facility)} union/upazila names -> {a.out}")


if __name__ == "__main__":
    main()
