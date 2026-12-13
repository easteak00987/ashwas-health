"""Run the case library without sending SMS or modifying patient records."""
import argparse
from datetime import datetime, timezone
import json
from statistics import median
import time
from unittest.mock import patch

from app import config
from app.ai import llm, writer
from app.ai.extract import extract
from app.ai.knowledge import index, LIBRARY, evidence
from app.db.models import AuditLog
from app.db.session import session
from app.rules.engine import evaluate_case


def evaluate(rows):
    traces, times = [], []
    correct = dict.fromkeys(("age", "weight", "breathing", "drugs", "danger"), 0)
    for row in rows:
        start = time.perf_counter()
        x, info = extract(row["text"])
        result = evaluate_case(x, info.ai_disagrees)
        reply, check = writer.write_reply("KQTRM", result, x)
        fields = dict(age=x.age_in_years(), weight=x.patient.weight_kg, breathing=x.vitals.resp_rate,
                      danger=sorted(x.danger_signs_reported),
                      drugs=sorted(d.raw.lower().split()[0] for d in x.planned_drugs if d.raw.strip()))
        errors = [key for key in correct if fields[key] != row["fields"][key]]
        for key in correct:
            correct[key] += key not in errors
        times.append(round((time.perf_counter()-start)*1000, 3))
        traces.append(dict(id=row["id"], sms=row["text"], source=row["source"], expected=row["expected"], verdict=result.verdict,
                           errors=errors, fallback=info.source=="fallback", fields=fields,
                           model=info.model, examples=info.examples, rules=[h.id for h in result.hits],
                           passages=evidence(x, result), blocked=check.blocked, writer=check.source, expected_fields=row["fields"],
                           checker=check.rejected, reply=reply, ms=times[-1]))
    red = [t for t in traces if t["expected"]=="RED"]
    green = [t for t in traces if t["expected"]=="GREEN"]
    misses = [t for t in traces if t["expected"]!=t["verdict"]]
    return dict(total=len(rows), families=len({r["family"] for r in rows}), fields=correct,
                agreement=len(rows)-len(misses), red=len(red),
                red_misses=[t["id"] for t in red if t["verdict"]!="RED"],
                green=len(green), over=sum(t["verdict"]=="AMBER" for t in green),
                blocked=sum(t["blocked"] for t in traces), fallback=sum(t["fallback"] for t in traces),
                median_ms=median(times), misses=misses, traces=traces)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    # Visit one message per source before spelling variations.
    rows = sorted(index(LIBRARY)[0],key=lambda row:row["id"].rsplit("-",1)[1])
    runs = {}
    if not args.offline and llm.available():
        runs[llm.model()] = evaluate(rows)
    with patch.object(llm, "available", return_value=False):
        runs["offline"] = evaluate(rows)
    data = dict(at=datetime.now(timezone.utc).isoformat(), runs=runs)
    with session() as db:
        AuditLog.__table__.create(db.get_bind(), checkfirst=True)
        db.add(AuditLog(kind="evaluation", summary="Case library evaluation", detail=data))
        db.commit()
    lines = ["# Case library evaluation", data["at"],
             "Grouped SMS variants, unreviewed. Regression results only. Each field includes absent values. Drug comparison uses the first token of each raw drug. Verdict scored before any clarification. Mixed runs include offline fallbacks."]
    for name, run in runs.items():
        lines += ["## "+name, "~~~json", json.dumps({k:v for k,v in run.items() if k not in ("traces","misses")},indent=2),"~~~"]
    print("\n".join(lines))
    if not args.offline:
        (config.ROOT/"docs/AI_EVAL.md").write_text("\n\n".join(lines),encoding="utf8")
        for run in runs.values():
            run.pop("traces")
        (config.DATA_DIR/"cases/latest.json").write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")
    if any(not r["red"] or r["red_misses"] for r in runs.values()):
        raise SystemExit("Release blocked: RED recall below 100% or missing RED cases")


if __name__ == "__main__":
    main()
