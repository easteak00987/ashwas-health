"""Backtest the outbreak signals on real Bangladesh dengue counts (OpenDengue V1.4, national, monthly).

Data: Clarke J et al. A global dataset of publicly available dengue case count data. Sci Data 2024;11:296.
      OpenDengue V1.4, figshare, https://doi.org/10.6084/m9.figshare.24259573 (CC BY 4.0).
Get it: download Temporal_extract_V1_4.zip from https://opendengue.org/data.html, then
        unzip -p Temporal_extract_V1_4.zip | grep -E '^"adm_0_name"|BANGLADESH' > temporal.bd.csv

Run: python scripts/backtest_signals.py data/external/opendengue/temporal.bd.csv

An "epidemic year" is our own label: more than twice the average cases of the 5 years before. For each year
we list the months each method alarmed and how many months before the peak the first alarm came.
"""
import csv
import sys
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.signals import recent_rise, seasonal_rise  # noqa: E402

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def load(path):
    rows = [r for r in csv.DictReader(open(path, encoding="utf8")) if r["T_res"] == "Month" and r["S_res"] == "Admin0"]
    return {(int(r["calendar_start_date"][:4]), int(r["calendar_start_date"][5:7])): int(float(r["dengue_total"]))
            for r in rows}


def alarms(series, year):
    """Months of `year` flagged by each method, using only data available up to that month."""
    out = {"recent": [], "seasonal": [], "both": []}
    keys = sorted(series)
    for m in range(1, 13):
        if (year, m) not in series:
            continue
        i = keys.index((year, m))
        recent = recent_rise([series[k] for k in keys[max(0, i - 4):i + 1]])["unusual"]
        # same month and its neighbours in the 5 years before (up to 15 values), as in the historical-limits method
        past = [series[(y, mm)] for y in range(year - 5, year)
                for mm in ((m - 2) % 12 + 1, m, m % 12 + 1) if (y, mm) in series]
        seasonal = bool((seasonal_rise(series[(year, m)], past) or {}).get("unusual"))  # None: under 3 years of history
        for name, hit in (("recent", recent), ("seasonal", seasonal), ("both", recent and seasonal)):
            if hit:
                out[name].append(m)
    return out


def main(path):
    series = load(path)
    first_year = min(y for y, _ in series)
    totals = {}
    for (y, _), c in series.items():
        totals[y] = totals.get(y, 0) + c
    rows = []
    for y in sorted(totals):
        if y - 5 < first_year or sum(1 for (yy, _) in series if yy == y) < 10:
            continue  # needs 5 earlier years and (nearly) a full year
        months = {m: c for (yy, m), c in series.items() if yy == y}
        rows.append({"year": y, "cases": totals[y], "peak": max(months, key=months.get),
                     "epidemic": totals[y] > 2 * mean(totals[p] for p in range(y - 5, y)), **alarms(series, y)})

    fmt = lambda ms: ",".join(MONTHS[m - 1] for m in ms) or "-"
    print(f"{'year':<6}{'cases':>8}  {'epidemic':<9}{'peak':<5} alarm months (both checks agree)")
    for r in rows:
        print(f"{r['year']:<6}{r['cases']:>8}  {'yes' if r['epidemic'] else 'no':<9}{MONTHS[r['peak'] - 1]:<5} {fmt(r['both'])}")
    print()
    for method in ("recent", "seasonal", "both"):
        caught = [r["peak"] - r[method][0] for r in rows if r["epidemic"] and r[method] and r[method][0] <= r["peak"]]
        epidemic = sum(r["epidemic"] for r in rows)
        quiet = [r for r in rows if not r["epidemic"]]
        false = sum(bool(r[method]) for r in quiet)
        print(f"{method:<9} caught {len(caught)}/{epidemic} epidemic years by the peak"
              + (f", {mean(caught):.1f} months ahead on average" if caught else "")
              + f"; alarms in {false}/{len(quiet)} non-epidemic years")


if __name__ == "__main__":
    main(sys.argv[1])
