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
- [ ] **Deletion requests by email or letter**: patients, families and doctors can delete or close their own accounts, and an admin can delete a patient in /admin. Decide how the admin checks that a request really comes from that person (for example a call back to the number on record). Owner: team lead.

## Monitoring and abuse protection
- [ ] **Cloudflare Turnstile**: create a widget in the Cloudflare dashboard (Turnstile, mode "Invisible", hostname = the site's domain). Put the site key in `NEXT_PUBLIC_TURNSTILE_SITE_KEY` (web build) and the secret in `TURNSTILE_SECRET_KEY` (API). Without them the sign-in code request has no bot check, only the rate limits. Owner: team lead.
- [ ] **Watch the global sign-in code limit**: `OTP_GLOBAL_PER_HOUR` (default 300). An error log line with `alert=otp_global_limit` means someone may be pumping SMS; set up a log alert on it. Owner: whoever runs the server.
- [ ] **Sentry**: create a project and set `SENTRY_DSN` (API) and `NEXT_PUBLIC_SENTRY_DSN` (web build). Off when empty. Owner: developer.
- [ ] **Uptime check** on `https://<api domain>/status` (for example UptimeRobot, every 5 minutes, alert by SMS or email). It returns 503 when the database is down. Owner: whoever runs the server.
- [ ] **Analytics (optional)**: a Plausible site for the domain, then set `NEXT_PUBLIC_PLAUSIBLE_DOMAIN`. Public pages only. Owner: team lead.

## Data (see docs/DATA_SOURCES.md)
- [ ] **Call to confirm the facility phones** in `backend/data/facilities.json` (531 hospitals, all of Bangladesh; registry facility contacts, not dialled). At least every hospital in the districts where Ashwas starts. Ask also whether each has 24-hour emergency care. Owner: team.
- [ ] **Find a phone for the 24 hospitals with none in the registry** (fields left empty, not guessed): Jashore, Gopalganj, Pabna, Cox's Bazar, Noakhali, Rangamati, Habiganj, Patuakhali, Chandpur, Netrakona, Naogaon, Nilphamari and Sunamganj Medical College Hospitals; Rajshahi Sadar Hospital; Begumganj (Noakhali), Manda (Naogaon), Babuganj (Barishal), Kaliganj (Satkhira), Dakshin Surma (Sylhet), Osmani Nagar (Sylhet), Naldanga (Natore), Eidgaon (Cox's Bazar), Dasar (Madaripur) and Guimara (Khagrachari) Upazila Health Complexes. Owner: team.
- [ ] **Tell village doctors to register with their upazila** (`REG <name> <union> <upazila>`): a union name alone is not enough for 1 in 5 unions, and then a RED reply can only say "nearest Upazila Health Complex". Owner: whoever onboards village doctors.
- [ ] **14 unconfirmed drug rows** (`verified=false` in `backend/data/drugs.csv`), and single-ingredient zinc and ORS brands, need a DGDA lookup by their registered names. Owner: team.

## Website
- [ ] **Image slots**: the site uses no photographs. If real photos are wanted (village doctor at work, a family reading an SMS), they must be real, with consent. Slots: landing hero background, "Who it's for" section. Owner: team.
- [x] **Decided 2026-12-14: keep the current score.** Landing Lighthouse mobile performance is 77–82 locally (accessibility, best practices, SEO 100; real LCP about 0.46 s). GSAP and Lenis already load after first paint. What remains is the six font files painted in the first screen, so 90 needs a visible choice: draw the header's Bangla word as an SVG on the landing, use font-display optional for the hero fonts, or a system monospace for the split-flap. Owner: team decides, developer builds.

## AI and follow-up release checks
- [ ] Move to a paid tier (any provider) before real patients' messages go to the AI; confirm the data-use terms.
- [ ] Use fictional data only in /try. Label and title redaction is best effort. Free Gemini is blocked in production. Only set GEMINI_FREE_TIER=false after confirming billing and data handling.
- [ ] Review all citations, exact age scopes, translations, missing links and reuse permissions. WHO archive downloads returned HTML for Pocket Book, AWaRe, HEARTS, diabetes and the training module. Obtain verified editions. Bangladesh DGHS IMCI, hypertension and diabetes PDFs still need verified direct publisher downloads.
- [ ] Validate the unreviewed library with a clinician and a separate held-out set. Inspect every RED miss. Do not equate mixed runs with model accuracy.
- [ ] Sign off the experimental trend deltas (TREND_BP_DELTA and TREND_SUGAR_DELTA) before TREND_SIGNED_OFF=true in production. Review anonymous union EWMA flags before acting. Verify consent, follow-up routing and test-result review ownership.
- [ ] Apply Alembic migrations before deploying. The approving doctor can order BP or HbA1c with an unedited plan. After enrolment and the due reminder the original village doctor sends RESULT <case code> <report>. The approving doctor sees the raw value in the dashboard. No automatic interpretation.
