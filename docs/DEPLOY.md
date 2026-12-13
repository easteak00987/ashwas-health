# Deploying Ashwas

This is the plan, step by step. Nothing here has been bought or created yet; each step names what a person must do.

## What runs where

| Piece | Where | Why |
| --- | --- | --- |
| API + reminder worker + Postgres | One VPS with a **fixed public IPv4** (for example a small VPS in Singapore) | Applink only accepts calls from an allow-listed server IP (error `E1303`) |
| Database | Managed Postgres with daily backups (or Postgres on the VPS with nightly `pg_dump` to off-site storage) | Patient data must survive a lost server |
| Web (Next.js) | Vercel, or the same VPS with the `web` container | Static-heavy site; Vercel is simplest |
| Sandbox | A **second** deployment with `APP_ENV=sandbox` and its own database | Demo video and judges; never touches production data |

## 1. Server

1. Rent a VPS (2 vCPU, 2 GB RAM is enough to start) with a static IPv4. Note the IP.
2. Send the IP to Applink (support@applink.com.bd) for the allow-list, and ask them for **their** egress IPs for `APPLINK_ALLOWED_IPS`.
3. Install Docker and the compose plugin. Open ports 80 and 443 only; keep 8000 and 5432 closed to the internet.
4. Point a domain at the IP, for example `api.<domain>` for the API and `<domain>` for the site.

## 2. HTTPS

Put Caddy or nginx in front of the API container. Caddy example (`/etc/caddy/Caddyfile`):

```
api.<domain> {
    reverse_proxy 127.0.0.1:8000
}
```

Caddy fetches and renews the certificate. Set `TRUSTED_PROXIES=127.0.0.1` so the API believes Caddy's `X-Forwarded-For`
(rate limits and the Applink IP allow-list need the real client address). Register these webhook URLs in the Applink portal:

```
https://api.<domain>/applink/sms/receive
https://api.<domain>/applink/ussd/receive
https://api.<domain>/applink/notify          (subscription + charging notifications)
```

## 3. Configuration

Copy `.env.example` to `.env` on the server and set at least:

```
APP_ENV=production
SITE_URL=https://<domain>
DATABASE_URL=postgresql+psycopg://...        # or leave it to docker-compose with POSTGRES_PASSWORD
APPLINK_MODE=live
APPLINK_APP_ID=...
APPLINK_API_KEY=...
APPLINK_ALLOWED_IPS=<Applink egress IPs>
CLINICAL_RULES_SIGNED_OFF=true               # only after a registered doctor signs off; see LAUNCH_CHECKLIST.md
```

and put the real facility list at `backend/data/facilities.json`. Production refuses to start if Applink is not live, the
rules are not signed off (unless `ALLOW_UNSIGNED_RULES=true` is set on purpose), the facility list is missing, or the
database schema is not current.

## 4. Start

```
docker compose up -d --build
docker compose exec api python -m app.admin create-admin --phone 01XXXXXXXXX --name "Full Name"
```

The `api` container runs `alembic upgrade head` before it starts serving. It never creates tables any other way and never
loads seed data. Exactly **one** `worker` container sends Kemon Achen reminders; each tick also takes a Postgres advisory
lock and claims each dose with a conditional update, so a second worker by mistake still sends every dose once.

Check: `curl https://api.<domain>/status` shows `"database": "ok"` and `"env": "production"`.

## 5. Web on Vercel

1. Import the repository, root directory `web`.
2. Environment variables: `BACKEND_URL=https://api.<domain>`, `NEXT_PUBLIC_USSD_CODE=<from Applink>`,
   `NEXT_PUBLIC_SANDBOX_URL=https://try.<domain>` (the sandbox site).
3. The web server forwards `/api/*` to the backend, so the browser only ever talks to `<domain>` and the session cookie stays
   first-party.

## 6. Backups and a tested restore

- Managed Postgres: turn on daily backups with at least 7 days kept, plus point-in-time recovery if offered.
- Self-hosted: nightly `docker compose exec postgres pg_dump -U ashwas -Fc ashwas > ashwas-$(date +%F).dump`, copied off the server.
- **Before launch, restore a backup into a fresh database and start a staging API on it.** Write down the date and how long
  it took in `docs/LAUNCH_CHECKLIST.md`. A backup that has never been restored is not a backup.

## 7. Sandbox deployment

A separate server or at least a separate compose project and database: `APP_ENV=sandbox`, `APPLINK_MODE=mock`,
`SITE_URL=https://try.<domain>`. It seeds itself on first start and can be reset from the Try it page.

## Logs

The API and worker log JSON lines to stdout with a `request_id` (also returned as the `X-Request-ID` header). Phone numbers,
referral tokens, sign-in codes and the Applink password are masked in every line. `docker compose logs -f api worker`.
