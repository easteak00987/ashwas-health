# Ashwas (আশ্বাস)

*Doctor er ashwas, poribarer ashwas.* Reassurance for the doctor, reassurance for the family.

Ashwas is our AppQuest 2.0 entry (hSenid / Applink with Banglalink). It works on any phone over SMS and USSD:

- **Ashwas Check**: a village doctor texts a case and the treatment they plan. Rules check the plan and reply GREEN (fine), AMBER (an MBBS doctor reviews it) or RED (refer now).
- **Kemon Achen**: daily medicine reminders and check-ins for patients, with alerts and weekly summaries for their family.
- **Ashwas Doctor**: a web dashboard where MBBS doctors review and approve AMBER cases.

The AI never makes medical decisions: it reads messy text and writes replies. A deterministic rule engine decides verdicts and doses, and doctors approve every AMBER case.

**Live demo: https://ashwas.vercel.app** (open `/try` for the phone simulator). The demo runs with simulated Applink so anyone can try it; real SMS through Applink reaches only the test SIMs Applink has whitelisted while the app is in Limited Production. The backend on Render's free plan sleeps when idle, so the first request after a pause can take up to a minute.

## How it fits together

```
Village doctor / patient / family phone
        │  SMS, Flash SMS, USSD  (Banglalink)
        ▼
Applink ──webhooks──▶ backend (FastAPI) ── rule engine decides ── doctor approves AMBER
                          ▲   LLM only reads and writes text (offline fallback if no key)
web (Next.js) ── /api ────┘   /  ·  /doctor  ·  /phone  ·  /family  ·  /r/<code>
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Applink APIs, mock vs live: [docs/APPLINK.md](docs/APPLINK.md) · Demo walkthrough: [docs/DEMO.md](docs/DEMO.md)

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

## Run the demo

1. Open **/phone**, pick a scenario, press **Next step** or **Play all**.
2. Open **/doctor**, pick a demo doctor, approve the AMBER case.
3. Open **/family** to see what the patient's son sees.

The six scenarios and a two-minute video script are in [docs/DEMO.md](docs/DEMO.md).

## Live AI and live Applink

Everything works with no keys: mock Applink and the offline AI fallback. To use a live LLM, copy `.env.example` to `.env` and set `ANTHROPIC_API_KEY` (or `LLM_PROVIDER=openai` / `gemini` with its key), then restart; the dashboard badge changes from "AI: fallback" to "AI: live". With both `OPENAI_API_KEY` and `GEMINI_API_KEY` set, `LLM_PROVIDER=openai` and `LLM_FALLBACK=gemini` make Gemini take over once OpenAI reaches its daily limit (`LLM_RPD_OPENAI`). Verdicts do not change: the rules decide them either way. Live Applink (`APPLINK_MODE=live`) follows Applink's published API contracts and is tested against hSenid's validating mock, but has not yet run against the real platform. Switching over step by step: [docs/GO_LIVE.md](docs/GO_LIVE.md); API details: [docs/APPLINK.md](docs/APPLINK.md); approval email drafts: [docs/APPLINK_EMAILS.md](docs/APPLINK_EMAILS.md).

> Demo only. Every clinical rule, dose and guideline citation is a placeholder that a qualified doctor must verify against Bangladesh national guidelines and WHO IMCI before any real use.

## Tools and disclosure

**AI tools used to build Ashwas.** The code, tests and docs in this repository were written with **Claude Code** (Anthropic's coding agent) and **OpenAI Codex**, working under the team's direction. hSenid's **Applink skill** for AI agents (`hSenidMobileCPaaS/Applink-as-a-Skill`) was used as the reference for Applink's API contracts, and its local mock server to test our live client. The skill is proprietary to hSenid and is not included in this repository.

**AI inside the running app.** Optional and off by default: with an API key in `.env`, Ashwas calls an LLM (OpenAI, Anthropic Claude or Gemini; the live demo uses OpenAI with Gemini as fallback) only to read SMS text and write replies. Verdicts and doses always come from the rule engine, and MBBS doctors approve AMBER cases.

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

**Originality.** All code in this repository was written during AppQuest 2.0 for this entry; the git history starts on 2026-12-13. Clinical rules, the drug list and facility data are demo placeholders written for the hackathon, not copied from a dataset, and must be verified before any real use.

## Layout

```
backend/   FastAPI app (app/), seed data and rules (data/), tests (tests/)
web/       Next.js app: landing, /doctor, /phone, /family, /r/<code>
docs/      PROGRESS, ARCHITECTURE, APPLINK, DEMO
```

Status: see [docs/PROGRESS.md](docs/PROGRESS.md).
