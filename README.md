<div align="center">

# Ashwas · আশ্বাস

**Reassurance, on any phone.**

[Try the SMS simulator](https://ashwas.vercel.app/try) · [Doctor dashboard](https://ashwas.vercel.app/doctor) · [Family view](https://ashwas.vercel.app/family) · [API status](https://ashwas-api-x33m.onrender.com/status)

[![Ashwas landing page with the Kemon Achen prompt](docs/screenshots/after/landing-1440.png)](https://ashwas.vercel.app/)

**Team FOUR04 · AUST · AppQuest 2.0 · Inter-University**<br>
Theme 02 — Human Potential, Health & Society · Category 04 — Healthcare, MedTech & Longevity

</div>

## One text, two chances to help

A village doctor in Bangladesh texts a proposed treatment. Ashwas checks the plan, gives a reviewing doctor the original context and follows up with the patient by SMS. The patient can use a basic phone.

> **Try a fictional case.** Open the [simulator](https://ashwas.vercel.app/try), choose the duplicate-medicine scenario and select **Play all**. Two different brand names map to the same active ingredient. Watch the case move to AMBER, then open the doctor dashboard in the same browser to see the review workflow.

| Signal | What happens next |
| :--- | :--- |
| 🟢 **GREEN** | No configured rule flags the plan. The provider gets the rule result and a follow-up option. |
| 🟠 **AMBER** | A clinician reviews missing information or a possible conflict and can edit the reply. |
| 🔴 **RED** | The referral message takes priority. The system does not wait for a paid review. |

With consent, **Kemon Achen** schedules reminders and records replies. A failed SMS and an unanswered reminder have different states. Family members can see the week's check-ins and alerts.

| Doctor review | Family follow-up |
| :---: | :---: |
| [![Review queue and case timeline](docs/screenshots/after/doctor-1440.png)](https://ashwas.vercel.app/doctor) | [![Weekly check-ins and family alerts](docs/screenshots/after/family-1440.png)](https://ashwas.vercel.app/family) |

## What we tested with Banglalink

**AshwasBD · Applink Limited Production · 14 December 2026**

| Service | Evidence and scope |
| :--- | :--- |
| Subscription | A whitelisted SIM received the confirmation prompt. After a low-balance attempt, recharge and reply **A**, the status lookup returned `REGISTERED`. The operator displayed BDT 69.50 including tax on a BDT 50 monthly plan. |
| Outbound SMS | Applink returned `S1000` and the team confirmed receipt on the test handset. |
| Incoming SMS and follow-up | The public demo simulates carrier callbacks and uses fictional cases. Live two-way delivery across the entire workflow remains to be validated. |
| CaaS | The BDT 10 review flow is tested in simulation. OTP verification leaves payment pending until a matching settlement notification arrives. |
| USSD | Menus are available in simulation. The current operator configuration excludes USSD. |

The **public demo** runs in sandbox mode. It does not charge a SIM. The first request may take a minute if the backend is asleep. Use fictional details only.

## Inside Ashwas

```mermaid
flowchart LR
    Phone[Basic phone] <--> Carrier[Banglalink / Applink]
    Carrier <-->|SMS and callbacks| API[FastAPI]
    Web[Next.js dashboards] <--> API
    API --> Rules[Versioned rules]
    Rules -->|AMBER| Review[Doctor review]
    Review --> API
    API <--> DB[(PostgreSQL)]
    DB --> Worker[Reminder scheduler]
    Worker --> Carrier
```

The language model extracts information and phrases replies. Deterministic rules assign the flag. A clinician handles AMBER decisions. Callback IDs persist across restarts, and the scheduler uses a database lock to avoid overlapping runs.

> **Clinical boundary** · This is a hackathon prototype. Rules and doses still require qualified clinical review. Do not use the demo to make treatment decisions.

[Architecture](docs/ARCHITECTURE.md) · [Applink contracts](docs/APPLINK.md) · [Carrier testing](docs/APPLINK_TESTING.md) · [Privacy](docs/PRIVACY.md) · [Data sources](docs/DATA_SOURCES.md) · [Launch checklist](docs/LAUNCH_CHECKLIST.md)

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/) (it installs Python 3.11+ for you), Node.js 20+ and git.

```bash
git clone https://github.com/easteak00987/ashwas-health.git
cd ashwas-health
npm install          # root helper (concurrently)
npm run setup        # backend deps (uv sync) + web deps (npm install)
npm run dev          # backend on :8000, web on :3000
```

Open http://localhost:3000. The demo database is created and seeded on first start.

Installing uv: Windows `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`; macOS / Linux `curl -LsSf https://astral.sh/uv/install.sh | sh`. The commands above are the same on all three systems.

| Command | What it does |
| --- | --- |
| `npm run dev` | Runs backend and web together |
| `npm run dev:backend:reload` | Backend alone with auto-reload, for backend work (run `npm run dev:web` beside it) |
| `npm run seed` | Rebuilds the demo database |
| `npm test` | Backend tests (pytest, no network). The live-Applink tests need hSenid's Applink skill installed (set `APPLINK_MOCK_DIR` if it is not in `~/.claude/skills/applink`) and skip otherwise |
| `npm run build` | Production build of the web app |

Open [localhost:3000/try](http://localhost:3000/try). A fresh local sandbox uses SQLite, mock Applink and a text fallback without API keys. Keep credentials server-side. See [.env.example](.env.example) for optional provider settings and [the deployment guide](docs/DEPLOY.md) for hosting.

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
