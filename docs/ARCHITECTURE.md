# Architecture

> **Clinical notice.** Every clinical number in Ashwas (danger-sign thresholds, dose ranges, vitals limits, interaction pairs, guideline citations) is a **demo placeholder**. A qualified doctor must verify each one against Bangladesh national guidelines and WHO IMCI before any real use. The same notice is at the top of every rules file and in the dashboard footer.

## The one design rule

**The AI does not make medical decisions.**

| Who | Decides |
| --- | --- |
| LLM (or the offline fallback) | Reads messy SMS into a structured case, proposes a generic name for a brand, asks one clarifying question, writes reply text, summarises for the doctor, reads free-text check-ins, writes the weekly family summary |
| Drug database | Which generic a brand really is (fuzzy match; no confident match → unknown → AMBER) |
| Rule engine | GREEN / AMBER / RED, dose ranges, duplicates, interactions, vitals alerts |
| Output checker | Blocks any reply that names a drug or a number the rule engine did not allow; a fixed template is sent instead |
| MBBS doctor | Approves, edits or escalates every AMBER case |

## Overview

```mermaid
flowchart LR
  subgraph Phones["Any phone (Banglalink)"]
    VD[Village doctor]
    PT[Patient]
    FM[Family]
  end
  Phones -- SMS / USSD --> AL[Applink APIs]
  AL -- webhooks --> API

  subgraph Backend["backend (FastAPI)"]
    API[api.py<br/>webhooks + REST]
    CONV[conversation/<br/>SMS router, Ashwas Check]
    AI[ai/<br/>extract, writer, prompts]
    FB[ai/fallback.py<br/>keyword extractor]
    RULES[rules/<br/>engine + output checker]
    DRUGS[drugs/<br/>brand → generic]
    KA[kemon_achen/<br/>enrolment, reminders, check-ins, vitals]
    REV[review/<br/>approve, edit, escalate]
    REF[referral/<br/>facility directory]
    ADP[applink/<br/>mock + live client]
    DB[(SQLite<br/>SQLAlchemy)]
  end

  API --> CONV --> AI
  AI --> FB
  CONV --> RULES --> DRUGS
  CONV --> REF
  API --> KA --> RULES
  API --> REV
  CONV & KA & REV --> ADP -- send --> AL
  CONV & KA & REV & API --> DB

  WEB["web (Next.js)<br/>/ · /doctor · /phone · /family · /r/code"] -- "/api/* (rewrite)" --> API
```

In mock mode (the default) the Applink client writes outgoing messages to an `outbox` table. The phone simulator polls `/outbox` and posts incoming SMS and USSD to the same webhook routes Applink would call.

## Ashwas Check: one SMS case

```mermaid
sequenceDiagram
  participant VD as Village doctor
  participant B as Backend
  participant R as Rule engine
  participant D as MBBS doctor
  VD->>B: SMS "meye 3 bochor 12kg ... dibo zimax syp + napa"
  B->>B: extract (LLM → Pydantic, retry once, else fallback)<br/>+ fallback cross-check of danger signs
  alt required field missing and no danger sign (max 2 rounds)
    B-->>VD: one clarifying question
    VD->>B: answer
  end
  B->>R: structured case
  R-->>B: verdict, rules fired, allowed plan
  alt RED
    B-->>VD: refer now: nearest facility, Ambulance 999 (fixed template)
    B-->>B: alert dashboard (and family, if a number was given)
  else AMBER
    B-->>VD: "Doctor dekhchen, 30 min er moddhe"
    B->>D: queue with AI summary, rule, guideline, draft
    D->>B: approve / edit / escalate
    B-->>VD: final reply
    B-->>VD: ৳10 fee: Applink sends an OTP, VD replies PAY <OTP>
  else GREEN
    B-->>VD: plan confirmed
  end
  B-->>VD: "Kemon Achen chalu korben?" (after a final plan)
```

## Modules (`backend/app/`)

| Module | What it does |
| --- | --- |
| `api.py` | Applink webhooks (`/applink/sms/receive`, `/applink/ussd/receive`, `/applink/subscription/notify`, `/applink/caas/charging-notification`, `/applink/notify`) and the REST API for the web app |
| `conversation/sms.py` | Routes an incoming SMS by sender: `REG`, `KA`, `DISP`, a case message, or a patient / family reply |
| `conversation/check.py` | Ashwas Check: clarifying questions, verdict routing, RED referral |
| `ai/llm.py` | Provider-agnostic client (Anthropic via the official SDK; OpenAI and Gemini over HTTP) |
| `ai/extract.py`, `ai/fallback.py` | Extraction with schema validation; the offline keyword extractor that always runs as a cross-check |
| `ai/writer.py`, `ai/prompts/` | Reply writer, doctor summary, check-in reader, weekly summary; versioned prompt files |
| `rules/engine.py`, `data/rules/*.yaml` | Rules as data with a small condition language (no `eval`); dose, duplicate and interaction checks; vitals rules |
| `rules/checker.py` | Output checker |
| `drugs/db.py`, `data/drugs.csv` | Brand → generic database (57 rows, all `verified=false`) |
| `kemon_achen/service.py` | Enrolment with OTP consent, dispense record, reminders, missed-dose and symptom escalation, USSD menus, vitals, weekly summary |
| `review/service.py` | Doctor approve / edit / escalate; the ৳10 review fee (CaaS OTP charge, `PAY <OTP>`, settlement) |
| `referral/directory.py`, `data/facilities.json` | Nearest facility by union (SAMPLE DATA) |
| `applink/client.py` | `ApplinkClient` interface: `MockApplink` (outbox) and `LiveApplink` (published Applink contracts) |
| `audit.py` | Audit log: every message in and out, rule fired, LLM call (prompt version, model, latency, fallback), doctor action |
| `clock.py` | Demo clock, so the demo can fast-forward a day |

The scheduler (APScheduler) runs `kemon_achen.tick()` every minute; `POST /demo/advance` moves the demo clock and runs the same tick.

## Data

SQLite through SQLAlchemy 2 (`DATABASE_URL`; Postgres-ready). Tables: `charges, village_doctors, patients, family_contacts, doctors, cases, case_messages, extractions, verdicts, rule_hits, review_actions, prescriptions, prescription_items, schedules, checkins, vitals, alerts, consents, subscriptions (mock), facilities, audit_log`, plus `outbox` (mock Applink) and `ussd_sessions`.

There are no migrations yet: `create_all` at start, and the demo database is rebuilt and reseeded when the models change (`npm run seed` does it by hand). Live mode may receive **masked** subscriber numbers; the code stores numbers as given.

## Web (`web/`)

Next.js 16 (App Router), Tailwind v4 tokens in `app/globals.css`, Motion, GSAP + ScrollTrigger, Lenis (landing only), lucide-react. `/api/*` is rewritten to the backend (`BACKEND_URL`), so there is no CORS setup.

| Route | Who | |
| --- | --- | --- |
| `/` | Judges, partners | Landing page |
| `/doctor` | MBBS doctor | Review queue, case detail, Kemon Achen patients, audit log |
| `/phone` | Demo | Three button phones with SMS, Flash SMS and USSD, and a scenario player |
| `/family` | Son or daughter | Week strip, check-ins, readings, alerts, summary |
| `/r/<code>` | Receiving hospital | Read-only referral summary |

## Tests

`npm test` runs pytest: every rule, dose checks, duplicates, the output checker, the fallback extractor, 39 vignettes (`tests/vignettes/cases.json`) with a test that every RED case is caught, and end-to-end runs of scenarios 1–5 through the mock Applink, plus scenarios 2 and 5 through the live Applink client against hSenid's validating mock (`tests/test_live_applink.py`). Tests never call an LLM or the real Applink.
