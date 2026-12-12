# Progress

## Done
- M1 Scaffold: repo layout, FastAPI backend with `/health`, Next.js 16 app with Tailwind v4 design tokens, root scripts (`npm run dev`, `npm test`, `npm run build`), `.env.example`.

- M2 Data and rules: SQLAlchemy data model (all tables from the brief plus a mock `outbox` and `ussd_sessions`), `npm run seed`, drug database (57 rows, `backend/data/drugs.csv`), rule engine with YAML rules (`backend/data/rules/`), dose checks, duplicate and interaction checks, output checker, 51 tests.

## Next
- M3 AI layer: provider-agnostic client, extraction, fallback extractor, reply writer, doctor summary.

## Decisions
- Python deps managed with `uv` (`backend/pyproject.toml`, non-packaged app). Python 3.11+.
- Next.js 16 (App Router, Turbopack). Tailwind v4 tokens live in `web/app/globals.css` (`@theme`), not a `tailwind.config` file, because Tailwind v4 is CSS-configured.
- The web app proxies `/api/*` to the backend via a Next rewrite, so no CORS setup is needed.

- Rules are YAML with a tiny condition language over "facts" the engine computes (`{fact: x, gte: 1}`, `all`, `any`, `not`). No `eval`, so rules stay data, not code.
- "Child" means under 12 years for weight-based dosing; IMCI fast-breathing thresholds apply under 5 years.
- A child dose is accepted within 5% of the mg/kg range (syrup ml rounding). Suggested child syrup doses round *down* to 0.5 ml so they never exceed the max.
- When the rules correct a plan (duplicate, wrong antibiotic, bad dose) the suggested plan uses the dose table's recommended dose; AMBER cases still go to a doctor.
- Antibiotic "indication" is a small table in `doses.yaml` (amoxicillin for fast breathing; azithromycin/cipro/metronidazole for bloody stool). Anything else with an antibiotic goes AMBER.
- Facilities are SAMPLE DATA with placeholder phone numbers in `backend/data/facilities.json`.

## Needs the team
- A qualified doctor must verify every clinical number and statement in `backend/data/rules/*.yaml` against Bangladesh national guidelines and WHO IMCI. All are demo placeholders.
- Verify `backend/data/drugs.csv` (brands, strengths, companies) against the DGDA registered-drug list; every row is `verified=false`.
- Real facility names and phone numbers for `backend/data/facilities.json`.

## Blocked

## Known issues
