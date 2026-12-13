"""Local evidence and few-shot search. No model output feeds the rule database."""
import json
import re
from functools import lru_cache
from rank_bm25 import BM25Okapi
from app.config import DATA_DIR
from app.rules.engine import load


def tokens(text):
    return re.findall(r"\w+", text.casefold())


@lru_cache
def index(path):
    rows = [json.loads(line) for line in (DATA_DIR / path).read_text(encoding="utf8").splitlines()]
    return rows, BM25Okapi([tokens(r["text"]) for r in rows])


def ranked(path, query):
    rows, search = index(path)
    return [rows[i] for i in search.get_scores(tokens(query)).argsort()[::-1]]


LIBRARY = "cases/library.jsonl"


def examples(text):
    from app.ai.llm import redact
    text = redact(text)
    excluded = {r["family"] for r in index(LIBRARY)[0] if tokens(redact(r["text"])) == tokens(text)}
    selected = []
    for row in ranked(LIBRARY, text):
        if row["family"] not in excluded:
            selected.append({k: row[k] for k in ("id", "text", "fields")})
            excluded.add(row["family"])
        if len(selected) == 3:
            break
    return selected


def excerpt(row, x):
    if row["id"] == "imci-5":
        signs = set(x.danger_signs_reported)
        for sign, question in (
            ("convulsions","Has the child had convulsions?"),
            ("unable_to_drink","Is the child able to drink or breastfeed?"),
            ("vomits_everything","Does the child vomit everything?"),
        ):
            if sign in signs and question in row["text"]:
                return question
    return row["quote"]


def evidence(x, result):
    age = x.age_in_years()
    if age is None or not 2/12 <= age < 5:
        return []
    links = {r["id"]: r.get("source_passage") for r in load("case_rules.yaml")}
    eligible = {links.get(hit.id) for hit in result.hits}
    symptoms = {s.name for s in x.symptoms}
    if "diarrhoea" in symptoms:
        eligible.add("imci-7")
    if age < 1:
        eligible.discard("imci-6")
    query = ("infant " if age < 1 else "child ") + " ".join(sorted(symptoms) + x.danger_signs_reported + [d.raw for d in x.planned_drugs])
    rows = ranked("knowledge/passages.jsonl", query)
    return [dict(id=r["id"], citation=f'WHO IMCI chart booklet, PDF p. {r["page"]}',
                 quote=excerpt(r,x), section=r["section"],
                 rules=[hit.id for hit in result.hits if links.get(hit.id) == r["id"]])
            for r in rows if r["id"] in eligible]


def citation(x, result):
    return "\n".join(f'Guideline ({r["section"]}): “{r["quote"]}” ({r["citation"]})'
                     for r in evidence(x, result))
