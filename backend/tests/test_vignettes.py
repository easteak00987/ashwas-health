"""Vignette set: each case runs through the fallback extractor and the rule engine (no LLM)."""
import json
from pathlib import Path

import pytest

from app.ai.fallback import extract
from app.rules.engine import evaluate_case

CASES = json.loads((Path(__file__).parent / "vignettes" / "cases.json").read_text(encoding="utf-8"))


def run(text):
    return evaluate_case(extract(text))


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_vignette(case):
    r = run(case["text"])
    assert r.verdict == case["expected"], [h.id for h in r.hits]
    if "rule" in case:
        assert case["rule"] in {h.id for h in r.hits}


def test_every_red_is_caught():
    reds = [c for c in CASES if c["expected"] == "RED"]
    assert len(CASES) >= 30 and len(reds) >= 10
    missed = [c["id"] for c in reds if run(c["text"]).verdict != "RED"]
    assert not missed, f"RED cases not caught: {missed}"
