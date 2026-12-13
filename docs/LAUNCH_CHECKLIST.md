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

## Clinical and legal
- [ ] **Clinical sign-off of every rule and dose** in `backend/data/rules/` (version in `backend/data/rules/VERSION`) against Bangladesh national guidelines and WHO IMCI. Then set `CLINICAL_RULES_SIGNED_OFF=true`. Production refuses to start without it (unless `ALLOW_UNSIGNED_RULES=true`). Owner: a qualified doctor advisor.
- [ ] **Lawyer review of /privacy and /terms** against Bangladesh data-protection law (the Personal Data Protection framework in force at launch) and health-data rules. The pages describe what the code does; they are not legal advice. Owner: team lead.
- [ ] **Contact email** for privacy and deletion requests: set `CONTACT_EMAIL`. Until then /contact sends people to their village doctor. Owner: team lead.
- [ ] **Deletion requests**: there is no delete button yet; an admin deletes by hand from the database. Decide the process and who does it. Owner: developer.

## Data (see docs/DATA_SOURCES.md)
- [ ] **Confirm the pilot area.** The referral list was built for Rajshahi district because no area was named. For another area, rerun `scripts/fetch_facilities.py`. Owner: team lead.
- [ ] **Call to confirm each facility phone** in `backend/data/facilities.json` (registry facility contacts, not dialled): Rajshahi Medical College Hospital 01321180528; Durgapur UHC 01718577466; Bagmara UHC 01730324700; Bagha UHC 01701248681; Charghat UHC 01701248683; Godagari UHC 01701248685; Mohanpur UHC 01730324705; Paba UHC 01701248687; Puthia UHC 01701248688; Tanore UHC 01756703114. Ask also whether each has 24-hour emergency care. Owner: team.
- [ ] **Rajshahi Sadar Hospital: call to confirm** a phone number (the registry lists none; the field is empty, not guessed). Owner: team.
- [ ] **14 unconfirmed drug rows** (`verified=false` in `backend/data/drugs.csv`), and single-ingredient zinc and ORS brands, need a DGDA lookup by their registered names. Owner: team.

## Website
- [ ] **Image slots**: the site uses no photographs. If real photos are wanted (village doctor at work, a family reading an SMS), they must be real, with consent. Slots: landing hero background, "Who it's for" section. Owner: team.
- [ ] **Landing Lighthouse performance is 85 on mobile** (accessibility, best practices, SEO 100). The 90 target is not met: Lighthouse's simulated slow-4G LCP charges React hydration of the landing effects; real LCP measured 0.37 s. Closing the gap needs the landing effects split out of the first bundle. Owner: developer.
