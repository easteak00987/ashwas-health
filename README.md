<div align="center">

# Ashwas · আশ্বাস

**Reassurance, on any phone.**

*Doctor er ashwas, poribarer ashwas.* Reassurance for the doctor, reassurance for the family.

[Website](https://ashwas.vercel.app) · [Try the SMS simulator](https://ashwas.vercel.app/try) · [Doctor dashboard](https://ashwas.vercel.app/doctor) · [Family view](https://ashwas.vercel.app/family) · [API status](https://ashwas-api-x33m.onrender.com/status)

[![Ashwas landing page with the Kemon Achen prompt](docs/screenshots/after/landing-1440.png)](https://ashwas.vercel.app/)

**Team FOUR04 · AUST · AppQuest 2.0 (hSenid · Applink · Banglalink)**<br>
Theme 02, Human Potential, Health & Society · Category 04, Healthcare, MedTech & Longevity

</div>

---

## Contents

[Live links](#live-links) · [The problem](#the-problem) · [What Ashwas does](#what-ashwas-does) · [Tested on Banglalink](#tested-on-the-real-banglalink-network) · [Architecture](#architecture) · [Tech stack](#tech-stack) · [Repository layout](#repository-layout) · [SMS commands](#sms-commands) · [API](#api) · [Run it locally](#run-it-locally) · [Configuration](#configuration) · [Tests](#tests) · [Deployment](#deployment) · [Security and privacy](#security-and-privacy) · [Documentation](#documentation) · [Project status](#project-status) · [Credits](#credits-and-disclosures)

## Live links

| What | Link | Notes |
| :--- | :--- | :--- |
| Website (frontend) | https://ashwas.vercel.app | Next.js on Vercel. Demo mode by default, with no charges and fictional data |
| SMS simulator | https://ashwas.vercel.app/try | Button phones for village doctor, patient and family, with playable scenarios |
| Ashwas Doctor (MBBS) | https://ashwas.vercel.app/doctor | Review queue, AMBER approval, audit trail |
| Village doctor | https://ashwas.vercel.app/vd | Send a case from the web, see replies and patients |
| Patient | https://ashwas.vercel.app/patient | Medicines, check-ins and readings |
| Family | https://ashwas.vercel.app/family | Week of doses, check-ins, alerts and the weekly summary |
| Admin | https://ashwas.vercel.app/admin | Doctors, village doctors, activity and AI checks |
| Demo API (backend) | https://ashwas-api-x33m.onrender.com/status | FastAPI on Render, mock Applink. [API docs](https://ashwas-api-x33m.onrender.com/docs) |
| Live carrier API | https://ashwas-live.onrender.com/status | Real Applink, restricted to the team's whitelisted test SIMs |
| Source code | https://github.com/easteak00987/ashwas-health | This repository |

The backends run on Render's free plan, so the first request after a quiet spell can take about a minute.

**Demo and live mode.** The header has a **Try live SMS** switch. Demo mode sends nothing to a real phone. Live mode sends real SMS through Applink. Only the team's whitelisted test SIMs can use it during Limited Production, and joining costs Tk 1.39 a day including tax.

## The problem

In rural Bangladesh, most people first visit an informal village doctor. There are an estimated 495,000 of them, against 145,000 formal doctors, nurses, paramedics and community health workers combined. Bangladesh has about 7 registered physicians per 10,000 people. Village doctors often learn treatment from pharmaceutical sales representatives. Many older patients stop taking their medicines, while their children work in Dhaka or abroad.

## What Ashwas does

Ashwas has three parts, and all of them work over plain SMS.

**1. Ashwas Check, for the village doctor on any phone.** The village doctor texts the case and the treatment they plan to give. Ashwas checks the plan and replies within a minute.

| Verdict | What happens |
| :--- | :--- |
| 🟢 **GREEN** | The plan matches the configured rules. The dose comes back confirmed. |
| 🟠 **AMBER** | Possible problems: a new long-term drug, a wrong antibiotic or dose, the same medicine twice, pregnancy, a young infant, or an unsure AI. The village doctor is told a doctor is reviewing, an MBBS doctor approves or edits the reply, and then the final answer is sent. |
| 🔴 **RED** | A danger sign. The village doctor gets "refer now" with the nearest facility and 999 at once, and the family is alerted. |

**2. Kemon Achen ("How are you?"), for the patient and family.** The patient consents with a code. The approved prescription then drives reminders and check-ins by SMS: `1` fine, `2` unwell, `3` medicine taken. An unwell or danger answer alerts the son or daughter and the village doctor. Missed doses raise alerts too. The family gets a weekly summary, and BP and blood sugar readings are checked by the same rules.

**3. Ashwas Doctor, for the MBBS doctor on the web.** The queue is sorted RED, AMBER, GREEN. Each case shows the structured summary, the rule that fired, the guideline, the draft reply and a full audit trail.

**Where the AI stops.** The language model only reads messy Banglish or Bangla, maps brand names to generic drugs, asks short clarifying questions and writes reply text. Deterministic, versioned rules decide every verdict and dose. An output checker blocks any reply that names a drug or number the rules did not allow. MBBS doctors approve every AMBER case. Without an API key, a rule-based extractor and template replies take over.

| Doctor review | Family follow-up |
| :---: | :---: |
| [![Review queue and case timeline](docs/screenshots/after/doctor-1440.png)](https://ashwas.vercel.app/doctor) | [![Weekly check-ins and family alerts](docs/screenshots/after/family-1440.png)](https://ashwas.vercel.app/family) |

## Tested on the real Banglalink network

The app is **AshwasBD** on Applink, in Limited Production with whitelisted test SIMs.

| Applink service | Result |
| :--- | :--- |
| Subscription | Joining works by SMS on a button phone (`START ashwassms` to 21213, then reply A) and by OTP on the website. Applink reports the SIMs as `REGISTERED`. |
| OTP | Web sign-up works with Applink's OTP. When Applink refuses a new code, the earlier code still works. |
| Outbound SMS | Delivered with `S1000` and confirmed on the handsets. Replies arrive from the sender **ASHWAS**. |
| Incoming SMS | Cases and replies sent to 21213 reach the live server and are answered. |
| Full flow (18 Dec 2026) | One case ran across three real SIMs in 17 minutes: case → GREEN dose → `KA` enrolment → patient consent by code → `DISP OK` and the prescription record → a chest-pain check-in → RED to the village doctor with the nearest Upazila Health Complex and 999, plus the family alert. |
| CaaS (Tk 10 review) | Tested in simulation. Payment stays pending until the charging notification arrives. |
| USSD | Menus work in the simulator. The current operator setup has no USSD. |

## Architecture

```mermaid
flowchart LR
    Phone[Any phone] <-->|SMS| Carrier[Banglalink / Applink]
    Carrier <-->|callbacks and API| Live[Live API<br/>FastAPI on Render]
    Browser[Browser] <--> Web[Next.js on Vercel]
    Web -->|demo mode| Demo[Demo API<br/>FastAPI on Render, mock Applink]
    Web -->|live mode| Live
    Live --> Rules[Versioned rules<br/>verdicts and doses]
    Demo --> Rules
    Rules -->|AMBER| Review[MBBS doctor review]
    Live <--> DB[(PostgreSQL on Supabase)]
    Demo <--> DB
    Live --> Worker[Reminder scheduler] --> Carrier
```

| Piece | Where it runs | Role |
| :--- | :--- | :--- |
| `web/` | Vercel | Landing page, simulator, dashboards. `web/proxy.ts` sends `/api` to the demo or the live backend, depending on the mode cookie |
| `backend/` (demo) | Render, `ashwas-api` | Sandbox profile with mock Applink, for the public demo |
| `backend/` (live) | Render, `ashwas-live` | Real Applink calls through a fixed-IP proxy. Accepts only whitelisted SIMs while testing |
| Database | Supabase PostgreSQL | Separate schemas and roles for demo and live. Sensitive columns are encrypted, and connections use verified TLS |

More detail is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tech stack

| Layer | Tools |
| :--- | :--- |
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic 2, APScheduler, Alembic, HTTPX, RapidFuzz |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Motion, GSAP, Lenis, lucide-react |
| Data | PostgreSQL (Supabase) in production, SQLite locally |
| Carrier | Applink SMS, Subscription, OTP and CaaS (USSD in the simulator) |
| AI (optional) | OpenAI, Anthropic Claude or Gemini, through one provider-agnostic client with a no-key fallback |
| Hosting | Vercel (web), Render (APIs), Fixie (static outbound IP for Applink) |

## Repository layout

```
backend/
  app/
    applink/       Applink client (mock and live), subscriptions, OTP
    conversation/  SMS and USSD flows for the village doctor
    ai/            LLM client, extraction, reply writer, summaries, fallback; prompts/ holds versioned prompts
    rules/         rule engine, dose checks, duplicates, interactions, output checker
    drugs/         brand → generic database
    kemon_achen/   enrolment, consent, reminders, check-ins, readings, alerts, weekly summary
    review/        AMBER queue, doctor actions, audit
    referral/      facility directory and referral codes
    db/            models, seed, encryption, migrations helpers
  data/            rules (YAML), drugs.csv, facilities
  tests/           pytest suite and clinical vignettes
  migrations/      Alembic
web/
  app/             routes: /, /try, /doctor, /vd, /patient, /family, /admin, /r/[code], /privacy, /terms, /contact
  components/      UI, doctor dashboard and landing components
  lib/             API client, session, Bangla and English dictionary
  proxy.ts         demo and live routing for /api
docs/              architecture, Applink, testing, deployment, privacy, security, progress
docker-compose.yml PostgreSQL, API, reminder worker and web, for self-hosting
```

## SMS commands

Send these to **21213**, starting with the keyword `ashwassms`. For example: `ashwassms KA 017XXXXXXXX 018XXXXXXXX Rahima`.

| Who | Message | What it does |
| :--- | :--- | :--- |
| Anyone | `START ashwassms` (then reply `A`) | Joins the Applink subscription |
| Anyone | `STOP ashwassms` | Leaves it and stops the daily charge |
| Village doctor | `REG <name> <union> <upazila>` | Registers as a village doctor |
| Village doctor | free text, e.g. `meye 5 bochor 18kg jor 1 din 101, dibo napa syp 10ml 6 ghonta por por` | Sends a case and the planned treatment |
| Village doctor | `KA <patient no> <family no> [name]` | Starts Kemon Achen. The patient gets a consent code |
| Village doctor | `DISP OK` | Confirms what was dispensed and records the prescription |
| Patient | the consent code | Gives consent |
| Patient | `1` / `2` / `3` | Fine / unwell (opens a short symptom menu) / medicine taken |
| Patient | `OSHUDH`, `MENU` | Lists my medicines / shows the menu |
| Patient | `BP 150/95`, `sugar 7.5` | Records a reading, which the rules check |
| Patient or family | `BANGLA`, `BANGLISH`, `ENGLISH` | Changes the SMS language |
| Family | `SUM` | Sends this week's summary now |

## API

The backend is a FastAPI app. The demo API publishes interactive docs at [/docs](https://ashwas-api-x33m.onrender.com/docs). Main groups:

| Group | Endpoints |
| :--- | :--- |
| Applink callbacks | `POST /applink/sms/receive`, `/applink/ussd/receive`, `/applink/subscription/notify`, `/applink/caas/charging-notification`, `/applink/notify` |
| Sign-in | `POST /auth/code`, `/auth/verify`, `/auth/signup`, `/auth/village-signup`, `/auth/logout` · `GET /auth/me` |
| Doctor review | `GET /cases`, `/cases/{id}` · `POST /cases/{id}/approve`, `/escalate`, `/ask` · `GET /audit`, `/signals`, `/followups` |
| Village doctor | `GET/POST /vd/cases` · `POST /vd/cases/{id}/reply`, `/dispense`, `/kemon-achen`, `/pay` · `GET /vd/me` |
| Kemon Achen | `GET /kemon/patients`, `/kemon/patients/{id}` · `POST /kemon/patients/{id}/stop`, `/kemon/summary` |
| Patient | `POST /patient/checkin`, `/patient/reading` · `GET /patient/menu/{name}` |
| Referral | `GET /r/{token}` (read-only case summary for the receiving hospital) |
| Admin | `GET /admin/doctors`, `/admin/village-doctors`, `/admin/activity`, `/admin/ai` |
| Health | `GET /status` |

## Run it locally

Prerequisites: [uv](https://docs.astral.sh/uv/) (it installs Python 3.11+ for you), Node.js 20+ and git.

```bash
git clone https://github.com/easteak00987/ashwas-health.git
cd ashwas-health
npm install          # root helper (concurrently)
npm run setup        # backend deps (uv sync) + web deps (npm install)
npm run dev          # backend on :8360, web on :3000
```

Open http://localhost:3000/try. The local sandbox needs no keys: it uses SQLite, mock Applink and the no-key AI fallback, and it creates and seeds the database on first start.

To install uv on Windows: `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`. On macOS or Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`.

| Command | What it does |
| --- | --- |
| `npm run dev` | Backend and web together |
| `npm run dev:hybrid` | Demo backend, carrier backend (port 8361) and web, to try the demo/live switch locally |
| `npm run dev:backend:reload` | Backend alone with auto-reload (run `npm run dev:web` beside it) |
| `npm run seed` | Rebuilds the demo database |
| `npm test` | Backend tests |
| `npm run build` | Production build of the web app |

## Configuration

Copy [.env.example](.env.example) to `.env`. Every variable is listed there, and everything is optional for the local demo. The main ones:

| Variable | Purpose |
| :--- | :--- |
| `APP_ENV` | `sandbox` (demo) or `production` |
| `DATABASE_URL` | SQLite locally, PostgreSQL in production |
| `LLM_PROVIDER`, `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` | Live AI. Leave the keys empty to use the fallback |
| `APPLINK_MODE` | `mock` (default) or `live` |
| `APPLINK_APP_ID`, `APPLINK_API_KEY`, `FIXIE_URL` | Applink credentials and the allow-listed outbound IP |
| `APPLINK_TESTING`, `APPLINK_TEST_NUMBERS` | Limited Production: only these SIMs are served |
| `APPLINK_ALLOWED_IPS` | Applink callback IPs. Production refuses to start without them |
| `BACKEND_URL`, `CARRIER_WEB_URL` | Where the web app sends demo and live API calls |

Keys stay on the server, and `.env` is git-ignored.

## Tests

```bash
npm test                                  # backend: 313 tests, no network
cd backend && uvx ruff check app tests scripts
cd web && npx tsc --noEmit && npm run lint && npx next build
```

The suite covers every clinical rule, the dose calculator, duplicates and interactions, the output checker, the fallback extractor, Applink contracts, the demo/live boundary, and end-to-end Kemon Achen flows through mock Applink. Clinical vignettes in `backend/tests/vignettes/` assert that every RED case is caught. The offline AI evaluation is described in [docs/AI_EVAL.md](docs/AI_EVAL.md).

## Deployment

- **Web:** Vercel, built from `web/`, deploys automatically from `main`.
- **APIs:** Render web services from `backend/Dockerfile`. `ashwas-live` deploys automatically. `ashwas-api` (demo) deploys manually.
- **Self-hosting:** `docker compose up --build` starts PostgreSQL, the API, one reminder worker and the web app.
- **Applink:** calls must leave from an allow-listed IP (the live server uses Fixie), and the callback URLs are set in the Applink portal.

Step-by-step instructions are in [docs/DEPLOY.md](docs/DEPLOY.md) and [docs/GO_LIVE.md](docs/GO_LIVE.md).

## Security and privacy

- Patient data columns are encrypted at rest. The database is reached over verified TLS, with separate least-privilege roles for demo and live.
- Sign-in uses short-lived, attempt-limited one-time codes, stored hashed. Login, OTP and SMS endpoints are rate-limited.
- Applink callbacks are checked by app ID and sender (and by IP allow-list in production), and they are idempotent by request ID.
- Prices and charges come from the server. A CaaS payment counts only after Applink's charging notification.
- Kemon Achen requires the patient's consent. Every message, rule hit, AI call and doctor action is in the audit log.

See [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) and [docs/PRIVACY.md](docs/PRIVACY.md).

> **Clinical boundary.** This is a hackathon prototype. Every clinical rule and dose is a placeholder until a qualified doctor checks it against Bangladesh national guidelines and WHO IMCI. Do not use Ashwas to make treatment decisions.

## Documentation

| Document | Contents |
| :--- | :--- |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design, data model, rule engine |
| [APPLINK.md](docs/APPLINK.md) | Every Applink API used, mock and live |
| [APPLINK_TESTING.md](docs/APPLINK_TESTING.md) | Testing on real SIMs in Limited Production |
| [DEMO.md](docs/DEMO.md) | Demo scenarios and walkthrough |
| [DEPLOY.md](docs/DEPLOY.md) · [GO_LIVE.md](docs/GO_LIVE.md) · [LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md) | Hosting and launch |
| [AI_EVAL.md](docs/AI_EVAL.md) · [AI_KNOWLEDGE.md](docs/AI_KNOWLEDGE.md) | AI evaluation and knowledge sources |
| [SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) · [PRIVACY.md](docs/PRIVACY.md) · [RECOVERY_AND_REVIEW.md](docs/RECOVERY_AND_REVIEW.md) | Security, privacy, backups |
| [DATA_SOURCES.md](docs/DATA_SOURCES.md) | Drug, facility and guideline sources |
| [PROGRESS.md](docs/PROGRESS.md) | What is done, decisions, and what the team still needs |

## Project status

The demo and the live carrier path both work end to end. Before a public launch, three things are still open:
- a doctor advisor must sign off on the clinical rules;
- the drug list must be checked against the DGDA register;
- Applink must provide its callback IPs.

[docs/PROGRESS.md](docs/PROGRESS.md) has the full list.

## Credits and disclosures

**AI tools used to build Ashwas.** The code, tests and docs in this repository were written with **Claude Code** (Anthropic's coding agent) and **OpenAI Codex**, working under the team's direction. hSenid's **Applink skill** for AI agents (`hSenidMobileCPaaS/Applink-as-a-Skill`) was used as the reference for Applink's API contracts, and its local mock server to test our live client. The skill is proprietary to hSenid and is not included in this repository.

**AI inside the running app.** Optional and off by default: with an API key in `.env`, Ashwas calls an LLM (OpenAI, Anthropic Claude or Gemini; the demo can use OpenAI) only to read SMS text and write replies. Verdicts and doses always come from the rule engine, and MBBS doctors approve AMBER cases.

**Main open-source libraries** (versions as installed):

| Library | Used for | Licence |
| --- | --- | --- |
| FastAPI 0.168 | Backend API | MIT |
| Uvicorn 0.56 | ASGI server | BSD-3-Clause |
| SQLAlchemy 2.1 | Database | MIT |
| Pydantic 2.14 | Data validation | MIT |
| HTTPX 0.29 | HTTP client (Applink, LLM providers) | BSD-3-Clause |
| APScheduler 3.11 | Medicine reminder scheduler | MIT |
| PyYAML 6.0 | Rule files | MIT |
| RapidFuzz 3.14 | Fuzzy brand-name matching | MIT |
| python-dotenv 1.2 | `.env` loading | BSD-3-Clause |
| anthropic 2.20 | Anthropic SDK (optional live AI) | Apache-2.0 |
| pytest 9.2 | Tests | MIT |
| Next.js 16.5, React 19.3 | Web app | MIT |
| Tailwind CSS 4.3 | Styling | MIT |
| Motion 15.0 | UI animation | MIT |
| GSAP 3.15 | Landing page scroll animation | GSAP Standard "no charge" licence (free, not open source) |
| Lenis 1.3 | Smooth scrolling on the landing page | MIT |
| lucide-react 1.91 | Icons | ISC |
| TypeScript 5.9 | Types | Apache-2.0 |
| concurrently 9.2 | Runs backend and web together | MIT |
| Inter, Inter Tight, Instrument Serif, Hind Siliguri, JetBrains Mono | Fonts (Google Fonts via `next/font`) | SIL Open Font License 1.1 |

**Originality.** All code in this repository was written during AppQuest 2.0 for this entry; the git history starts on 2026-12-13. Clinical rules are provisional. The [source register](docs/DATA_SOURCES.md) documents the DGHS facility directory and other reference data.
