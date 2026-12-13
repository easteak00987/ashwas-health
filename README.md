# Ashwas (আশ্বাস)

*Doctor er ashwas, poribarer ashwas.* Reassurance for the doctor, reassurance for the family.

Ashwas is our AppQuest 2.0 entry (hSenid / Applink with Banglalink). It works on any phone over SMS and USSD:

- **Ashwas Check**: a village doctor texts a case and the treatment they plan. Rules check the plan and reply GREEN (fine), AMBER (an MBBS doctor reviews it) or RED (refer now).
- **Kemon Achen**: daily medicine reminders and check-ins for patients, with alerts and weekly summaries for their family.
- **Ashwas Doctor**: a web dashboard where MBBS doctors review and approve AMBER cases.

The AI never makes medical decisions: it reads messy text and writes replies. A deterministic rule engine decides verdicts and doses, and doctors approve every AMBER case.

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
| `npm test` | Backend tests (pytest, no network) |
| `npm run build` | Production build of the web app |

## Run the demo

1. Open **/phone**, pick a scenario, press **Next step** or **Play all**.
2. Open **/doctor**, pick a demo doctor, approve the AMBER case.
3. Open **/family** to see what the patient's son sees.

The six scenarios and a two-minute video script are in [docs/DEMO.md](docs/DEMO.md).

## Live AI and live Applink

Everything works with no keys: mock Applink and the offline AI fallback. To use a live LLM, copy `.env.example` to `.env` and set `ANTHROPIC_API_KEY` (or `LLM_PROVIDER=openai` / `gemini` with its key), then restart; the dashboard badge changes from "AI: fallback" to "AI: live". Verdicts do not change: the rules decide them either way. Live Applink (`APPLINK_MODE=live`) follows Applink's published API contracts but has not yet run against the real platform: see [docs/APPLINK.md](docs/APPLINK.md).

> Demo only. Every clinical rule, dose and guideline citation is a placeholder that a qualified doctor must verify against Bangladesh national guidelines and WHO IMCI before any real use.

## Layout

```
backend/   FastAPI app (app/), seed data and rules (data/), tests (tests/)
web/       Next.js app: landing, /doctor, /phone, /family, /r/<code>
docs/      PROGRESS, ARCHITECTURE, APPLINK, DEMO
```

Status: see [docs/PROGRESS.md](docs/PROGRESS.md).
