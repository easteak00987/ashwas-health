# Case library evaluation

2026-12-13T15:24:31.792647+00:00

Grouped SMS variants, unreviewed. Regression results only. Each field includes absent values. Drug comparison uses the first token of each raw drug. Verdict scored before any clarification. Mixed runs include offline fallbacks.

## gemini-3.5-flash-lite

~~~json

{
  "total": 162,
  "families": 42,
  "fields": {
    "age": 162,
    "weight": 162,
    "breathing": 162,
    "drugs": 162,
    "danger": 162
  },
  "agreement": 162,
  "red": 68,
  "red_misses": [],
  "green": 28,
  "over": 0,
  "blocked": 0,
  "fallback": 159,
  "median_ms": 7.8265
}

~~~

## offline

~~~json

{
  "total": 162,
  "families": 42,
  "fields": {
    "age": 162,
    "weight": 162,
    "breathing": 162,
    "drugs": 162,
    "danger": 162
  },
  "agreement": 162,
  "red": 68,
  "red_misses": [],
  "green": 28,
  "over": 0,
  "blocked": 0,
  "fallback": 162,
  "median_ms": 1.4555
}

~~~