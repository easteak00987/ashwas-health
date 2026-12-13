"""Add DGDA-registered brands to data/drugs.csv from the raw rows scripts/fetch_dgda_brands.py saved.

Rules, so the list helps recognition without changing any clinical behaviour:
- existing rows keep their order and values (the first row per generic drives dose maths); they only gain
  source/checked/dar_no and verified=true when DGDA lists the same brand, generic and strength;
- new rows are appended: human use, single ingredient, oral forms only;
- a new brand is skipped if it is ambiguous in DGDA (two generics), shorter than 4 letters, or within the
  matcher's fuzzy cut-off of another generic's name or of a Banglish word the extractor or our test cases use.

    uv run python scripts/add_dgda_brands.py raw.json
"""
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from rapidfuzz import fuzz

sys.path.insert(0, str(Path(__file__).parent.parent))
from app.ai import fallback  # noqa: E402
from app.drugs.db import MATCH_THRESHOLD  # noqa: E402

DATA = Path(__file__).parent.parent / "data"
FIELDS = ["brand", "generic", "strength", "form", "company", "aware_class", "verified", "source", "checked", "dar_no"]
FORMS = {"tablet": "tablet", "xr tablet": "tablet", "sr tablet": "tablet", "er tablet": "tablet", "mups tablet": "tablet",
         "dr tablet": "tablet", "rapid tablet": "tablet", "orodispersible tablet": "tablet", "odt tablet": "tablet",
         "mouth dissolving tablet": "tablet", "capsule": "capsule", "syrup": "syrup", "suspension": "suspension",
         "powder for suspension": "suspension", "granules for suspension": "suspension", "pellets for suspension": "suspension",
         "oral solution": "syrup", "paediatric drops": "drops"}


def strength(r: dict) -> str:
    s = r["strength_text"]
    s = s[len(r["dgda_generic"]):] if s.lower().startswith(r["dgda_generic"].lower()) else s
    return re.sub(r"\s+", "", s)


def vocabulary() -> set[str]:
    words = set(fallback.STOPWORDS)
    for group in (fallback.SYMPTOMS, fallback.DANGER, fallback.SEX):
        for v in group.values():
            words.update(w for phrase in v for w in phrase.split())
    words.update(w.strip() for w in fallback.BN_WORDS.values())
    for f in [DATA / "scenarios.json", Path(__file__).parent.parent / "tests" / "vignettes" / "cases.json"]:
        words.update(re.findall(r"[a-z][a-z\-]*", f.read_text(encoding="utf-8").lower()))
    return {w for w in words if len(w) >= 3}


def main(raw_path: str) -> None:
    raw = json.load(open(raw_path, encoding="utf-8"))
    source, checked = raw["source"], raw["checked"]
    rows = list(csv.DictReader(open(DATA / "drugs.csv", encoding="utf-8")))
    dgda = [r for r in raw["rows"] if r["form"].lower() in FORMS and not re.search(r"\bvet", f"{r['brand']} {r['company']}", re.I)]

    by_brand = defaultdict(list)
    for r in dgda:
        by_brand[r["brand"].lower()].append(r)

    for row in rows:  # confirm existing rows; never change their clinical columns
        row.setdefault("source", "")
        hits = [r for r in by_brand.get(row["brand"].lower(), []) if r["generic"] == row["generic"]]
        same = [r for r in hits if strength(r).lower() == row["strength"].lower()]
        if same:
            row.update(verified="true", source=source, checked=checked, dar_no=same[0]["dar"])
        for k in FIELDS:
            row.setdefault(k, "")

    aware = {r["generic"]: r["aware_class"] for r in rows}
    names = {r["brand"].lower(): r["generic"] for r in rows} | {r["generic"]: r["generic"] for r in rows}
    words = vocabulary()
    added, skipped = [], defaultdict(int)
    seen = {(r["brand"].lower(), r["strength"].lower()) for r in rows}
    for brand, regs in sorted(by_brand.items()):
        generics = {r["generic"] for r in regs}
        if len(generics) > 1:
            skipped["registered under two generics"] += 1
            continue
        generic = generics.pop()
        if brand not in names:
            if len(brand) < 4:
                skipped["shorter than 4 letters"] += 1
                continue
            if any(g != generic and fuzz.ratio(brand, n) >= MATCH_THRESHOLD for n, g in names.items()):
                skipped["too close to another generic's name"] += 1
                continue
            if any(fuzz.ratio(brand, w) >= MATCH_THRESHOLD for w in words) or any(p in words for p in brand.split()):
                skipped["too close to a Banglish word"] += 1
                continue
        elif names[brand] != generic:
            skipped["existing brand, different generic"] += 1
            continue
        for r in regs:
            key = (brand, strength(r).lower())
            if key in seen:
                continue
            seen.add(key)
            added.append({"brand": r["brand"], "generic": generic, "strength": strength(r), "form": FORMS[r["form"].lower()],
                          "company": r["company"], "aware_class": aware.get(generic, ""), "verified": "true",
                          "source": source, "checked": checked, "dar_no": r["dar"]})
        names[brand] = generic

    with open(DATA / "drugs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows + added)
    print(f"confirmed {sum(r['verified'] == 'true' for r in rows)}/{len(rows)} existing rows; added {len(added)} rows "
          f"({len({a['brand'].lower() for a in added})} brands); skipped brands: {dict(skipped)}")


if __name__ == "__main__":
    main(sys.argv[1])
