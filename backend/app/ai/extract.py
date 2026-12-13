"""Case extraction: LLM when a key is set (validated, one retry), the rule-based extractor otherwise.

The fallback extractor always runs too. If it sees a danger sign the LLM missed (or the reverse),
both are kept and the case is flagged so the rules send it to a doctor.
"""
from dataclasses import dataclass, field
from pathlib import Path
import json
from app.ai.knowledge import examples

from app.ai import fallback, llm
from app.ai.schema import DANGER_SIGNS, SYMPTOMS, Extraction
from app.rules.engine import required_missing

PROMPTS = Path(__file__).parent / "prompts"


def prompt(name: str) -> str:
    return (PROMPTS / name).read_text(encoding="utf-8")


@dataclass
class ExtractInfo:
    source: str  # llm | fallback
    model: str = ""
    prompt_version: str = ""
    latency_ms: int = 0
    attempts: list[str] = field(default_factory=list)  # errors from failed LLM attempts
    ai_disagrees: bool = False
    examples: list[str] = field(default_factory=list)
    provider: str = ""


def extract(text: str) -> tuple[Extraction, ExtractInfo]:
    rules_view = fallback.extract(text)
    if not llm.available():
        return rules_view, ExtractInfo(source="fallback")
    system = (prompt("extract_v2.txt")
              .replace("{symptoms}", ", ".join(SYMPTOMS))
              .replace("{danger_signs}", ", ".join(DANGER_SIGNS)))
    info = ExtractInfo(source="llm", model=llm.model(), prompt_version="extract_v2+library1")
    shots = examples(text)
    info.examples = [s["id"] for s in shots]
    system += "\nAbbreviated examples (age in years, weight kg, breathing per minute). Return full schema:\n" + json.dumps(shots, ensure_ascii=False)
    for _ in range(2):  # one retry, then fall back
        out, meta = llm.complete_json(system, text, Extraction)
        info.latency_ms += meta.latency_ms
        if out is not None:
            info.model, info.provider = meta.model, meta.provider  # the fallback provider may have answered
            return merge(out, rules_view, info), info
        info.attempts.append(meta.error)
        if meta.error in {"Exhausted", "HTTPStatusError", "ReadTimeout", "ConnectError"}:
            break
    info.source = "fallback"
    return rules_view, info


def merge(ai: Extraction, rules_view: Extraction, info: ExtractInfo) -> Extraction:
    ai_signs, rule_signs = set(ai.danger_signs_reported), set(rules_view.danger_signs_reported)
    if ai_signs != rule_signs:
        info.ai_disagrees = True
        ai.danger_signs_reported = sorted(ai_signs | rule_signs)  # never drop a danger sign
    ai.danger_signs_reported = [d for d in ai.danger_signs_reported if d in DANGER_SIGNS]
    ai.other_problems += [s.name.replace("_", " ") for s in ai.symptoms if s.name not in SYMPTOMS]  # keep, don't drop
    ai.other_problems = [p[:80] for p in ai.other_problems if p.strip()][:5]
    ai.concern = (ai.concern or "").strip()[:200] or None
    ai.symptoms = [s for s in ai.symptoms if s.name in SYMPTOMS]
    ai.missing_fields = required_missing(ai)
    return ai
