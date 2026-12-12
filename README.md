# Ashwas (আশ্বাস)

*Doctor er ashwas, poribarer ashwas.* Reassurance for the doctor, reassurance for the family.

Ashwas is our AppQuest 2.0 entry (hSenid / Applink with Banglalink). It works on any phone over SMS and USSD:

- **Ashwas Check**: a village doctor texts a case and the treatment they plan. Rules check the plan and reply GREEN (fine), AMBER (an MBBS doctor reviews it) or RED (refer now).
- **Kemon Achen**: daily medicine reminders and check-ins for patients, with alerts and weekly summaries for their family.
- **Ashwas Doctor**: a web dashboard where MBBS doctors review and approve AMBER cases.

The AI never makes medical decisions: it reads messy text and writes replies. A deterministic rule engine decides verdicts and doses, and doctors approve every AMBER case.

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/) (Python 3.11+) and Node.js 20+.

```bash
npm install          # root helper (concurrently)
npm run setup        # backend deps (uv sync) + web deps (npm install)
npm run dev          # backend on :8000, web on :3000
```

Then open http://localhost:3000.

| Command | What it does |
| --- | --- |
| `npm run dev` | Runs backend and web together |
| `npm test` | Backend tests (pytest) |
| `npm run build` | Production build of the web app |

Copy `.env.example` to `.env` to change settings. Everything works with no keys (mock Applink, fallback AI).

## Layout

```
backend/   FastAPI app (app/), seed data (data/), tests (tests/)
web/       Next.js app: landing, /doctor, /phone, /family
docs/      PROGRESS, ARCHITECTURE, APPLINK, DEMO
```

Status: see [docs/PROGRESS.md](docs/PROGRESS.md).
