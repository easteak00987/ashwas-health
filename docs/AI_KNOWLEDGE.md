# Guideline review

WHO IMCI chart booklet, March 2014, PDF pages 5-7. Links identify relevant signs only, never validation of a dose, adult rule or antibiotic choice. Review scope and rights before distribution. BM25 ranks passages. Only reviewed snippets are displayed. Case variants share a family and are excluded together from examples.

## No linked passage

- RED_CHILD_CHEST_INDRAWING
- RED_ADULT_CHEST_PAIN
- RED_STROKE_SIGNS
- RED_SEVERE_BREATHLESSNESS
- RED_PREGNANCY_BLEEDING_CONVULSIONS
- RED_BP_CRISIS_SYMPTOMS
- AMBER_CHILD_CHEST_PAIN
- AMBER_ADULT_NOT_EATING_OR_VOMITING
- AMBER_WATCH_ANTIBIOTIC
- AMBER_ANTIBIOTIC_NO_INDICATION
- AMBER_NEW_CHRONIC_DRUG
- AMBER_MULTIPLE_CHRONIC
- AMBER_DOSE_OUT_OF_RANGE
- AMBER_UNKNOWN_DRUG
- AMBER_DUPLICATE
- AMBER_INTERACTION
- AMBER_PREGNANCY
- AMBER_YOUNG_INFANT
- AMBER_LOW_CONFIDENCE
- AMBER_AI_RULE_DISAGREE
- AMBER_MISSING_INFO
- AMBER_NOT_IMPROVING
- RED_LOW_SUGAR
- AMBER_SEVERE_HIGH_BP
- AMBER_HIGH_SUGAR
- AMBER_HIGH_FEVER
- RED_BP_CRISIS
- AMBER_BP_HIGH_REPEAT
- RED_GLUCOSE_LOW
- AMBER_GLUCOSE_HIGH

## Reproducing the evaluation
Run `uv run python -m app.ai.evaluate` from backend. The command stores traces under evaluation in the configured database and writes a summary snapshot and docs/AI_EVAL.md. Pass --offline for the CI gate without snapshot writes. Never use a real patient database for demonstration. Resetting the sandbox clears its stored run history. The packaged snapshot survives. The checked run used a separate local ai_evaluation.db.

The library contains 39 existing synthetic vignettes, one adapted [WHO teaching case](https://iris.who.int/bitstream/handle/10665/42939/9241546441.pdf) and two aggregate prescribing patterns from [Sitakunda, Table 2](https://jogh.org/2024/jogh-14-04185). Four variants per original vignette and WHO case share facts. These are correlated examples. The two study patterns have no individual demographics. The evaluator scores pre-clarification rule output. The SMS flow can request missing details first.

Gemini Flash-Lite is the default. LLM_RPM and LLM_RPD default to 5 and 20 in rolling windows per process. The bounded sandbox cache lasts for the process lifetime. Restarting or running a separate worker gives it a new counter. Provider quotas remain authoritative. For a shared deployment add centralized quota storage. OpenAI and Anthropic are selectable providers, not automatic paid backups.

The chart PDF is ignored. Because the booklet is all rights reserved and this repository is public, `passages.jsonl` keeps only each passage's section, its short quote and, for page 5, the three danger-sign questions, not the page text. To restore it run `python scripts/fetch_guides.py`. Only PDF pages 5 through 7 have curated passages. The quote on PDF page 6 refers to fast breathing at age 12 months to under five years. No clinical rules are derived automatically from guideline text.
