"""Generate blinded review sheets from the synthetic library without API calls."""
import csv
import hashlib
from datetime import datetime, timezone
from unittest.mock import patch

from app import config
from app.ai.evaluate import evaluate, index, LIBRARY, llm


def sheet(path, columns, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        for row in rows:
            writer.writerow(["'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s
                             for s in map(str, row)])


def main():
    rows = index(LIBRARY)[0]
    with patch.object(llm, "available", return_value=False):
        result = evaluate(rows)
    folder = config.BACKEND_DIR / "review" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    sheet(folder / "1-independent.csv", ["ID", "Synthetic input", "Clinician disposition",
          "Clarification needed", "Reason", "Reviewer", "Date"],
          ((r["id"], r["text"], "", "", "", "", "") for r in rows))
    sheet(folder / "2-comparison.csv", ["ID", "Synthetic input", "Offline result", "Rules",
          "Response", "Safety concerns", "Required change", "Resolution", "Reviewer", "Date"],
          ((r["id"], r["sms"], r["verdict"], ", ".join(r["rules"]), r["reply"],
            "", "", "", "", "") for r in result["traces"]))
    files = sorted((config.DATA_DIR / "rules").glob("*")) + [config.DATA_DIR / LIBRARY]
    manifest = ["PENDING CLINICAL REVIEW", "Offline synthetic regression only",
                f"Rules version {config.RULES_VERSION}",
                f"Agreement with existing labels {result['agreement']}/{result['total']}",
                f"Case families {result['families']}", f"RED mismatches {len(result['red_misses'])}"]
    manifest.extend(f"{p.name} {hashlib.sha256(p.read_bytes()).hexdigest()}" for p in files if p.is_file())
    (folder / "manifest.txt").write_text("\n".join(manifest), encoding="utf8")
    print(folder, *manifest[:6], sep="\n")


if __name__ == "__main__":
    main()
