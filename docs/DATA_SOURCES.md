# Data sources

Every piece of real-world data in Ashwas, where it came from, and when it was checked. Clinical rules and doses are not data from these sources: they still need a doctor's sign-off (see `docs/LAUNCH_CHECKLIST.md`).

How it was collected: public pages only, the JSON those pages themselves load, one request every 4 seconds, nothing behind a login, captcha or paywall. No Kaggle or other unofficial datasets. No personal phone numbers of doctors or staff, and no BMDC doctor search.

## Hospitals for referrals: `backend/data/facilities.json`

| | |
|---|---|
| Source | DGHS public facility registry, https://hrm.dghs.gov.bd/public/facility-registry (the JSON its table loads: `/public/facility-registry/facilities/datatable/json`, and `/public/unions/json` for each upazila's unions) |
| robots.txt | `User-agent: * / Disallow:` (nothing disallowed), checked 2026-12-13 |
| Checked | 2026-12-13 |
| Area | Rajshahi district (Rajshahi division). The pilot area was not named, so the example given in the request was used; rerun the script for another district |
| Taken | Upazila Health Complexes, district/general hospitals and medical college hospitals marked active: name, Bangla name, type, division, district, upazila, the registry's facility mobile (`mobile_1`), facility email, the facility's registry profile URL and the date checked. Plus the union names of each upazila, so a village doctor's union finds its Upazila Health Complex |
| Result | 11 facilities (9 Upazila Health Complexes, Rajshahi Sadar Hospital, Rajshahi Medical College Hospital), 76 union and upazila names |
| Not taken | Staff, doctors, personal numbers. City-corporation wards (the default hospital covers them) |
| Rebuild | `cd backend && uv run python scripts/fetch_facilities.py --division-id 3 --district Rajshahi` |

Phones are the registry's facility contact field and were not dialled. Rajshahi Sadar Hospital has no phone in the registry, so its phone is empty and SMS replies show only its name. A union the list does not know goes to the default, Rajshahi Medical College Hospital.

`backend/data/facilities.sandbox.json` keeps the fictional facilities for the sandbox only; production (`APP_ENV=production`) loads `facilities.json`.

## Medicine brand names: `backend/data/drugs.csv`

| | |
|---|---|
| Source | DGDA Allopathic Drug Database, http://180.211.137.202:9310/Allopathic/ , linked from https://dgda.gov.bd ("এ্যালোপ্যাথিক ড্রাগ ডাটাবেজ"). Its "Generic Wise Search" page and that page's name lookup |
| robots.txt | none on the database server (404) or on dgda.gov.bd (404), so nothing is disallowed; checked 2026-12-13 |
| Checked | 2026-12-13 |
| Generics searched | paracetamol, amoxicillin, azithromycin, cefixime, ciprofloxacin, metronidazole, omeprazole, esomeprazole, amlodipine, losartan, metformin, gliclazide, salbutamol, cetirizine, fexofenadine, ibuprofen, diclofenac |
| Taken | For each registered product: trade name, company, strength, dosage form, DAR (registration) number. Columns added to the CSV: `source`, `checked`, `dar_no` |
| Rebuild | `uv run python scripts/fetch_dgda_brands.py raw.json`, then `uv run python scripts/add_dgda_brands.py raw.json` |

What changed in the CSV:

- **The 57 original rows keep their order and every clinical column** (brand, generic, strength, form, company, AWaRe class). Doses use the first row for a generic, so dose behaviour is unchanged; a test pins this.
- **43 original rows confirmed**: DGDA lists the same brand, generic and strength, so they now have `verified=true`, the source, the date and the DAR number. `verified` means only that the brand-to-generic mapping and strength are registered with DGDA. It says nothing about doses.
- **14 original rows not confirmed** (still `verified=false`): Napa Extra, Diamicron, Voltalin (strength differs), Reofen, Orsaline-N, Xinc, Baby Zinc, and the interaction-table generics that were not searched (Ecosprin, Anclog, Warfarin, Simvastatin, Spironolactone, Flugal, Theophylline).
- **4,259 rows added (2,840 brands)**, appended after the original list. DGDA publishes no sales or usage figures, so "common" could not be judged from the official source; every registered brand that passed these filters was added:
  - human use only (no veterinary products or bolus/water-soluble-powder forms), single-ingredient products, oral forms (tablets, capsules, syrups, suspensions, paediatric drops);
  - skipped 72 brands shorter than 4 letters, 154 too close to a Banglish word the extractor uses or our test cases contain, 51 too close to another generic's name, 1 registered under two generics. "Too close" means within the matcher's fuzzy cut-off (85), so a typo cannot land on a different medicine more easily than before.
- AWaRe class for added rows is copied from the same generic's existing rows. No dose, rule or threshold was changed.

Not found under the names searched: single-ingredient zinc and oral rehydration salts. The team should look them up in the DGDA database by their registered names.
