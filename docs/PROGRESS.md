# Progress

## Done
- M1 Scaffold: repo layout, FastAPI backend with `/health`, Next.js 16 app with Tailwind v4 design tokens, root scripts (`npm run dev`, `npm test`, `npm run build`), `.env.example`.

## Next
- M2 Data model, seed command, drug database, rule engine, output checker.

## Decisions
- Python deps managed with `uv` (`backend/pyproject.toml`, non-packaged app). Python 3.11+.
- Next.js 16 (App Router, Turbopack). Tailwind v4 tokens live in `web/app/globals.css` (`@theme`), not a `tailwind.config` file, because Tailwind v4 is CSS-configured.
- The web app proxies `/api/*` to the backend via a Next rewrite, so no CORS setup is needed.

## Needs the team

## Blocked

## Known issues
