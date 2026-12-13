# Launch checklist: what people (not code) must do before real patients use Ashwas

Each item names who should do it. Nothing here can be faked in code.

## Accounts and access
- [ ] **Create the first admin** on the production server: `uv run python -m app.admin create-admin --phone 01XXXXXXXXX --name "..."`. Owner: team lead.
- [ ] **Verify every doctor's BMDC number** on the BMDC register before approving them in /admin. Owner: admin. (Ashwas does not scrape or call the BMDC site.)

## Applink
- [ ] **Get the Applink egress IP list** from support@applink.com.bd and set `APPLINK_ALLOWED_IPS`. Applink signs nothing; without the allow-list, the charging-notification webhook is guarded only by our random transaction ids. Owner: team lead.
- [ ] **Confirm sign-in SMS**: login codes go out as ordinary SMS through Applink (not the Applink OTP API, which is for subscription consent). Confirm with Applink that this use is allowed and how it is billed. Owner: team lead.

## Hosting (see docs/DEPLOY.md)
- [ ] **Rent a VPS with a fixed IPv4** and send the IP to Applink for the allow-list. Owner: team lead (needs a payment card).
- [ ] **Domain and HTTPS** for the site and the API. Owner: team lead.
- [ ] **Managed Postgres with daily backups**, and a **tested restore** (write the date here). Owner: whoever runs the server.
- [ ] **Build and start the Docker images once** (`docker compose up --build`): the Dockerfiles were written without a running Docker daemon, so the image build is untested. Owner: developer.
- [ ] **Run the migrations against real Postgres** once (`alembic upgrade head`); they were tested on SQLite only. Owner: developer.
- [ ] **A separate sandbox deployment** (`APP_ENV=sandbox`, own database) at the URL in `NEXT_PUBLIC_SANDBOX_URL`. Owner: developer.
