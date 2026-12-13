"""Fetch DGDA-registered brands for the generics Ashwas has rules for, from the DGDA Allopathic Drug Database
(linked from dgda.gov.bd). Public search pages only, one request every few seconds. Writes the raw rows as JSON;
scripts/add_dgda_brands.py picks which rows go into data/drugs.csv.

    uv run python scripts/fetch_dgda_brands.py raw.json [generic ...]   # names given: fetch only those, merged into raw.json
"""
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date

BASE = "http://180.211.137.202:9310/Allopathic/"
DELAY = 4
# generic in drugs.csv -> name the DGDA search uses for the single-ingredient product
GENERICS = {
    "paracetamol": "Paracetamol", "amoxicillin": "Amoxicillin", "azithromycin": "Azithromycin", "cefixime": "Cefixime",
    "ciprofloxacin": "Ciprofloxacin", "metronidazole": "Metronidazole", "omeprazole": "Omeprazole",
    "esomeprazole": "Esomeprazole", "amlodipine": "Amlodipine", "losartan": "Losartan Potassium", "metformin": "Metformin Hydrochloride",
    "gliclazide": "Gliclazide", "salbutamol": "Salbutamol", "cetirizine": "Cetirizine Dihydrochloride",
    "fexofenadine": "Fexofenadine Hydrochloride", "ibuprofen": "Ibuprofen", "diclofenac": "Diclofenac Sodium", "zinc": "Zinc",
    "ors": "Oral Rehydration Salt",
}


def fetch(url: str, data: dict | None = None) -> str:
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "Ashwas drug list builder"})
    with urllib.request.urlopen(req, timeout=90) as r:
        out = r.read().decode("utf-8", errors="replace")
    time.sleep(DELAY)
    return out


def main(out_path: str, only: list[str]) -> None:
    old = json.load(open(out_path, encoding="utf-8"))["rows"] if only else []
    rows = [r for r in old if r["generic"] not in only]
    for generic, name in GENERICS.items():
        if only and generic not in only:
            continue
        options = json.loads(fetch(f"{BASE}Ajax_GeneriC_Name_Search.php?" + urllib.parse.urlencode({"term": name})))
        exact = [o for o in options if o["label"].strip().lower() == name.lower()]
        if not exact:
            print(f"{generic}: no single-ingredient entry named {name!r}; options were {[o['label'] for o in options][:8]}")
            continue
        page = fetch(f"{BASE}?Generic_Wise_Search", {"post_id": exact[0]["value"]})
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
            c = [html.unescape(re.sub(r"<[^>]+>", "", td)).strip() for td in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(c) >= 6:
                rows.append({"generic": generic, "dgda_generic": exact[0]["label"], "company": c[1], "brand": c[2],
                             "strength_text": c[3], "form": c[4], "dar": c[5]})
        print(f"{generic}: {sum(r['generic'] == generic for r in rows)} rows")
    json.dump({"source": BASE, "checked": date.today().isoformat(), "rows": rows}, open(out_path, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
