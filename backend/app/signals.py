"""Outbreak signals from case counts. Statistics only, no trained model: two standard surveillance checks.

- recent_rise: this period against an exponentially weighted average of the periods just before (EWMA).
  Works from the first weeks of use, but on its own it also fires at the start of every normal season.
- seasonal_rise: this period against the same period in earlier years ("historical limits", CDC, Stroup 1989).
  Needs 3 earlier years (this period and its two neighbours in each), and only fires when a season is bigger than usual for that time of year.
"""
from datetime import date, timedelta
from statistics import mean, pstdev

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, clock, config
from app.db.protected import demo_scope
from app.applink.client import client
from app.db.models import Alert, Case, VillageDoctor

MIN_CASES = 3  # below this, a "rise" is noise


def recent_rise(counts: list[int]) -> dict:
    """counts: oldest first, the last one is the current period."""
    *before, now = counts
    baseline = before[0] if before else 0
    for value in before[1:]:
        baseline = 0.4 * value + 0.6 * baseline
    threshold = max(MIN_CASES, baseline + 3 * max(1, baseline) ** 0.5)  # about 3 standard deviations for counts
    return {"method": "recent", "count": now, "baseline": round(baseline, 1), "threshold": round(threshold, 1),
            "unusual": now >= threshold}


def seasonal_rise(now: int, same_period_before: list[int]) -> dict | None:
    """same_period_before: counts for this period and its two neighbours in earlier years. None if under 3 years."""
    if len(same_period_before) < 9:
        return None
    baseline = mean(same_period_before)
    threshold = max(MIN_CASES, baseline + 2 * pstdev(same_period_before))
    return {"method": "seasonal", "count": now, "baseline": round(baseline, 1), "threshold": round(threshold, 1),
            "unusual": now > threshold}


WINDOW = 7  # days: one "week" is the 7 days ending today, so Monday morning is not compared with a full week


def window_of(day: date, today: date) -> int:
    """0 for the last 7 days, 1 for the 7 before, and so on."""
    return (today - day).days // WINDOW


def compute(s: Session, union: str | None = None) -> dict:
    """Anonymised symptom counts for the last 5 windows of 7 days, per union, and the unions flagged now.
    A case counts once per symptom; the same SMS sent again by the same village doctor within a day counts once."""
    today = clock.now().date()
    q = (select(Case.created_at, Case.extraction, Case.raw_text, Case.village_doctor_id, VillageDoctor.union)
         .join(VillageDoctor, Case.village_doctor_id == VillageDoctor.id)
         .where(Case.created_at >= clock.now() - timedelta(days=5 * 365 + 2 * WINDOW))
         .order_by(Case.created_at))
    if union:
        q = q.where(VillageDoctor.union == union)
    if config.SANDBOX:  # each sandbox visitor sees an outbreak only in the cases they sent themselves
        q = q.where(Case.demo_owner.is_not_distinct_from(demo_scope.get()))
    # shortcut: reads 5 years of cases per call, fine at pilot scale; keep daily counts in a table if it grows
    counts: dict[tuple[str, str], dict[int, int]] = {}
    cases: dict[str, dict[int, int]] = {}  # all cases per union and window, to tell an outbreak from more users
    last_sent: dict[tuple[int, str], object] = {}
    for created, extraction, raw, vd_id, u in s.execute(q).all():
        key = (vd_id, " ".join((raw or "").lower().split()))
        if key in last_sent and created - last_sent[key] < timedelta(days=1):
            continue  # a resend of the same message, not a new patient
        last_sent[key] = created
        w = window_of(created.date(), today)
        per_union = cases.setdefault(u or "unknown", {})
        per_union[w] = per_union.get(w, 0) + 1
        for name in {sym.get("name") for sym in (extraction or {}).get("symptoms", []) if sym.get("name")}:
            per = counts.setdefault((name, u or "unknown"), {})
            per[w] = per.get(w, 0) + 1
    oldest = max((w for per in counts.values() for w in per), default=0)  # windows before Ashwas ran are unknown, not 0
    totals: dict[str, list[int]] = {}
    unions: dict[str, dict[str, int]] = {}
    flagged: dict[str, list[dict]] = {}
    for (name, u), per in counts.items():
        series = [per.get(w, 0) for w in range(4, -1, -1)]  # oldest first, the last 7 days last
        if not any(series):
            continue
        totals[name] = [a + b for a, b in zip(totals.get(name, [0] * 5), series)]
        if series[4]:
            unions.setdefault(name, {})[u] = series[4]
        # the same 7 days and the windows either side, 1 to 5 years ago (52 windows of 7 days is 364 days)
        past = [per.get(w, 0) for y in range(1, 6) for d in (-1, 0, 1) if (w := 52 * y + d) <= oldest]
        recent, seasonal = recent_rise(series), seasonal_rise(series[4], past)
        # more village doctors joining raises every count; an outbreak raises this symptom's share of all cases
        all_now, all_before = cases[u].get(0, 0), sum(cases[u].get(w, 0) for w in range(1, 5))
        share = {"now": round(series[4] / all_now, 2),
                 "before": round(sum(series[:4]) / all_before, 2) if all_before else None}
        if (u != "unknown" and recent["unusual"] and (seasonal is None or seasonal["unusual"])
                and (share["before"] is None or share["now"] > share["before"])):
            flagged.setdefault(name, []).append({"union": u, "recent": recent, "seasonal": seasonal, "share": share})
    order = sorted(totals, key=lambda n: (-totals[n][4], -sum(totals[n]), n))
    return {"windows": [(today - timedelta(days=WINDOW * w + WINDOW - 1)).isoformat() for w in range(4, -1, -1)],
            "symptoms": [{"name": n, "counts": totals[n], "unions": unions.get(n, {}),
                          "unusual": [f["union"] for f in flagged.get(n, [])], "signals": flagged.get(n, [])}
                         for n in order]}


WORDS = {"fever": "jor", "cough": "kashi", "diarrhoea": "patla paikhana", "diarrhea": "patla paikhana",
         "vomiting": "bomi", "rash": "gaye dana", "fast_breathing": "druto shash"}


def notify(s: Session, union: str | None) -> None:
    """Text every village doctor in a union the first time a symptom is flagged there in 7 days.
    It is a signal to look for danger signs and refer early, not a diagnosis."""
    if not union:
        return
    since = clock.now() - timedelta(days=WINDOW)
    for sym in compute(s, union)["symptoms"]:
        for flag in sym["signals"]:
            marker = f"signal:{sym['name']}:{union}:{(demo_scope.get() or '')[:12]}"
            if s.scalar(select(Alert.id).where(Alert.to_phone == marker, Alert.created_at >= since)):
                continue
            text = (f"Ashwas shotorkota: {union} e gotho 7 dine {flag['recent']['count']} jon "
                    f"{WORDS.get(sym['name'], sym['name'].replace('_', ' '))} er rogi, shadharoner cheye beshi. "
                    f"Bipod chinho dekhle druto refer korun.")
            s.add(Alert(level="SIGNAL", to_phone=marker, text=text, created_at=clock.now()))
            doctors = s.scalars(select(VillageDoctor).where(VillageDoctor.union == union)).all()
            for vd in doctors:
                client(s).send_sms(vd.phone, text)
            audit.log(s, "alert", f"outbreak signal: {sym['name']} in {union}", {"count": flag["recent"]["count"]})
