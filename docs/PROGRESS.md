# Progress

## Production pass (2026-12-13)

Five phases from the production brief, plus real referral and drug data. Each phase was committed and pushed with tests, the TypeScript check and `next build` passing, and all six sandbox scenarios run end to end afterwards (same message counts every time: 2, 6, 3, 1, 19, 2). Backend tests: 147 before, 179 now.

**What changed**
1. **Accounts and route locks** (`Phase 1`). Doctors, admins and family members sign in with a 6-digit SMS code; doctors sign up with their BMDC number and wait for an admin. Every patient-data route checks the role; family members see only their own relative. Applink webhooks are checked (application id, password where Applink sends it, IP allow-list). Referral links use a 128-bit token, expire after 72 hours, show no phone numbers and are rate limited. CORS, rate limits, security headers, body limits, generic errors, masked logs; the AI never sees phone numbers or names; no database wipe outside the sandbox.
2. **Sandbox split** (`Phase 2`). `APP_ENV=production|sandbox`. Demo wording is gone; the sandbox lives at `/try` (`/phone` redirects). Production refuses to start without live Applink, a database, a facility list and clinical sign-off (or the explicit `ALLOW_UNSIGNED_RULES`).
3. **Deploy stack** (`Phase 3`). Postgres + Alembic migrations, one worker for reminders with idempotent sends, Dockerfiles and compose, JSON logs with request ids, `/status` checks the database, `docs/DEPLOY.md`.
4. **Website finishing** (`Phase 4 polish`). Titles, descriptions, share image and icons from the hero, `robots.txt`/`sitemap.xml` (public pages only), `noindex` on the dashboard, family view, admin and referral pages; `/privacy`, `/terms`, `/contact` linked in the footer; a 404 whose pulse flattens into "404" and comes back when you reach for the homepage link; a calm error page. Fixed: sideways scroll on /doctor and /admin at 360–390 px, a missing focus ring on the phone input, verdict-badge contrast, scroll areas not reachable by keyboard, keypad labels, `lang="bn"` on Bangla text, slashed zero on all monospace codes, "(demo)" in guideline citations. A real `STOP` reply now ends Kemon Achen, so the privacy page's promise is true.
5. **Motion** (`Phase 5 motion`). Public pages crossfade (220 ms) on navigation, the dashboard does not; landing headings rise in on scroll and the hero texture drifts slower than the page (CSS scroll-driven, off the main thread, off with reduced motion); buttons press; the approve toast draws a tick; a new AMBER case glows amber briefly and is announced to screen readers. One motion scale in `globals.css` (`--dur-fast/base/slow`, `--ease-out-soft`). The optional hero SMS loop was not built. There are no copy buttons on the site, so there was no "copied" tick to add.
6. **Real data** (`Real data`, `Referrals nationwide`). Referral hospitals for all of Bangladesh (531, with 3,930 unions) from the DGHS registry; a RED referral never names a hospital it is unsure of; 2,840 DGDA-registered brands added to the drug list; sources in `docs/DATA_SOURCES.md`.

**Checks run**
- axe (serious and critical) on every page at 360 px: none left. No sideways scroll at 360 px on any page.
- Lighthouse mobile, landing: performance 78 → 85, accessibility, best practices and SEO 100. **The 90 target is not met**: measured LCP in a real browser is 0.37 s, but Lighthouse's simulated slow-4G LCP is 4.1 s, charged to React hydrating the landing effects. Loading GSAP after first paint made it worse (74), so that change was reverted. Recorded in the launch checklist.
- Scrolling the landing page with 4× CPU throttling: 99 fps average, worst frame 30 ms.
- Reduced motion: scroll reveals, parallax and page crossfades are all off.

**Screenshots** (`docs/screenshots/before` and `docs/screenshots/after`; landing, /doctor, /family at 390 and 1440 px). "Before" was taken after Phases 1–3, which changed wording and sign-in but not the look; "after" is the final state. Visible differences: /doctor at 390 px no longer scrolls sideways (its tabs wrap), "(demo)" is gone from citations, and the landing footer has an About column (Privacy, Terms, Contact). The rest of the look is unchanged on purpose.

**Words left after the demo/sample/placeholder/mock/simulator/fake/dummy search**
- `/demo/*` API paths called by `web/app/try/page.tsx`: sandbox-only routes, never shown to users and absent in production.
- Backend docstrings and comments, and the env var name `DEMO_TIME_ACCELERATION` in a sandbox-only error message.
- `applink: mock` on the sandbox `/status` and `{"mock": true}` in sandbox audit details: true statements about the sandbox.

**What is left for people** (details in `docs/LAUNCH_CHECKLIST.md`): clinical sign-off of every rule and dose; lawyer review of the privacy and terms pages; call the hospitals to confirm their phones (24 have none listed); the first admin account; Applink's IP list and approval; a server, domain, Postgres with backups; one real Docker build and one migration run on Postgres; the 14 unconfirmed drug rows; any real photos.

## Summary (overnight build, 2026-12-13)

All ten milestones are done and pushed; stretch goals partly done (see below). From a fresh clone, `npm install && npm run setup && npm run dev` gives the full demo at http://localhost:3000 with no keys: mock Applink and the offline AI fallback.

- **Works end to end:** all six demo scenarios (GREEN, AMBER wrong antibiotic + doctor approval, RED referral + family alert, duplicate medicine, new hypertension → Kemon Achen with OTP consent, reminders, check-ins, alerts and weekly summary, Bangla script) in the Try it page `/try`; the Ashwas Doctor dashboard `/doctor` (queue, case detail, approve / edit / escalate, Kemon Achen patients, signals, audit); the family view `/family`; the hospital referral page `/r/<code>`; the landing page `/`.
- **Safety design held throughout:** rules decide every verdict and dose, the output checker vets AI-written text, doctors approve AMBER. Every clinical number is a demo placeholder (notice in rules files, docs and the dashboard footer).
- **Checks:** 135 backend tests (live-Applink tests need hSenid's Applink skill installed) (rules, doses, duplicates, output checker, fallback extractor, 39 vignettes with every RED caught, end-to-end scenarios 1–5, scenarios 2 and 5 also through the live Applink client); `next build` passes; pages checked in a browser at desktop and phone widths; landing reduced-motion checked.
- **For the team first:** read "Needs the team" (approval emails in docs/APPLINK_EMAILS.md, then docs/GO_LIVE.md; LLM key; a doctor to verify every clinical rule, DGDA check of the drug list, sources for landing figures) and "Known issues".
- **Stretch:** done: signals chart (dashboard Signals tab), 3D phone on the landing page (pointer-tilt phone). Not done: live LLM provider switch in the dashboard (the provider is chosen in `.env`; the badge shows which is live), Bangla-script replies toggle (waiting on Applink's answer about Bangla Unicode SMS).

## Code review (2026-12-13, after the overnight build)
- Output checker: a number written as a dose (mg, ml, tab, bar, din) must come from the allowed plan, not from the case. Before, "12 ml" passed when the child weighed 12 kg.
- Antibiotic indication: "fast breathing" now counts only when the breathing rate really is fast for the age (an operator-precedence slip let the word alone count).
- New case rules (demo placeholders): RED_LOW_SUGAR (< 4 mmol/L), AMBER_SEVERE_HIGH_BP (>= 180/120 even without symptoms or BP medicine), AMBER_HIGH_SUGAR (> 16.7 mmol/L), AMBER_HIGH_FEVER (>= 104 F).
- Kemon Achen refuses a case whose reply the doctor edited (see Known issues).
- A reading the patient sends by SMS ("165/100", "BP 150/95", "sugar 7.5") is now recorded and checked by the vitals rules. Before, it was read as an unclear check-in and alerted the family with "onno somossa" (found while walking through the demo).
- New tests in `backend/tests/test_review_fixes.py`; 144 backend tests pass, TypeScript check and `next build` pass.

## Done
- M1 Scaffold: repo layout, FastAPI backend with `/health`, Next.js 16 app with Tailwind v4 design tokens, root scripts (`npm run dev`, `npm test`, `npm run build`), `.env.example`.

- M2 Data and rules: SQLAlchemy data model (all tables from the brief plus a mock `outbox` and `ussd_sessions`), `npm run seed`, drug database (57 rows, `backend/data/drugs.csv`), rule engine with YAML rules (`backend/data/rules/`), dose checks, duplicate and interaction checks, output checker, 51 tests.

- M3 AI layer: provider-agnostic LLM client (`backend/app/ai/llm.py`), extraction with Pydantic validation and one retry, rule-based fallback extractor (Banglish + Bangla script), reply writer guarded by the output checker, doctor summary, check-in interpreter, weekly family summary, versioned prompts in `backend/app/ai/prompts/`. 70 tests, all in fallback mode.

- M4 Applink mock and Ashwas Check: `ApplinkClient` with mock (outbox) and live skeleton (`TODO(applink-docs)` markers), webhooks `/applink/sms/receive` and `/applink/notify`, SMS router (REG, case messages), clarifying questions (max 2 rounds, never before a RED), verdict routing (GREEN reply, AMBER queue + "doctor reviewing", RED referral with nearest facility, family and dashboard alerts), doctor approve / edit / escalate API with ৳10 mock CaaS charge, referral lookup `/r/<code>`, audit log. Scenarios 1-4 pass end to end (`backend/tests/test_flow.py`).

- M5 Try it `/try`: three button phones (village doctor, patient, family) with SMS threads, Flash SMS popup, keypad, scenario player (step / play all / reset / +1 day) driven by `backend/data/scenarios.json`. Scenarios 1-4 play end to end; scenario 2 includes the doctor's approval.

- M6 Ashwas Doctor dashboard `/doctor`: demo doctor sign-in, review queue (RED → AMBER → GREEN, "Needs review" / "All cases"), case detail (patient line, danger signs, symptoms, vitals, the original SMS, AI summary, planned drugs with brand → generic, every rule fired with its guideline, the plan the rules allow, editable draft with SMS-part counter, Approve / Edit / Escalate to RED with confirmation), per-case audit trail, global audit log tab, toasts, demo clinical notice in the footer. Scenario 2 is fully demoable.

- M7 Kemon Achen: `KA <patient> <family> [name]` after a final plan → OTP consent from the patient → family welcome + mock subscription → `DISP OK` (or `DISP <names>`) records what was dispensed → Flash SMS reminders at dose times (APScheduler every minute, plus `POST /demo/advance` to fast-forward). Replies `3` taken / `1` fine / `2` symptom menu; chest pain or breathlessness → RED to patient, family and village doctor; other symptoms → AMBER to family and village doctor. Two missed doses in a row → family; 2 days without any reply → village doctor. USSD (`*213#` in the simulator): BP / sugar readings checked by the vitals rules, "Amar oshudh", check-in. Weekly family summary (Friday evening, or "Send summary now", or family texts SUMMARY). `/family` view and a Kemon Achen tab in the dashboard. Scenario 5 runs end to end (test_kemon_achen.py).

- M8 Landing page `/`, in the design-system order: split-flap "KEMON ACHEN?" hero → before/after drag (raw SMS vs the structured case, keyboard-operable slider) → scroll-scrubbed sticky phone story (5 steps, GSAP ScrollTrigger) → clip-path grow of the dashboard → spotlight reveal + "what the AI does / never does" → particle map of Bangladesh with the impact figures → who it's for → Applink & Banglalink with the one 3D spot (pointer-tilt phone showing the USSD menu) → footer. Lenis smooth scroll on the landing page only. Every effect has a reduced-motion fallback (checked with emulated `prefers-reduced-motion: reduce`). Checked at 1366 px and 375 px with no horizontal overflow.

- M9 Tests and polish: 34 vignettes in `backend/tests/vignettes/cases.json` (the 6 scenarios plus misspellings, Bangla script, missing weight / BP, pregnancy, young infant, unknown drug, overdose, 14 RED cases), each with an expected verdict, plus a test that every RED case is caught. The set found three RED phrasings the offline extractor missed ("ogyan", "buk vitore dhuke", "nisteje / jagano jacche na"); fixed. End-to-end tests for scenarios 2 and 5 run through the mock Applink. Referral lookup page `/r/<code>` for the receiving hospital. Skip link on the landing page; loading, empty and error states on every app page. 117 backend tests pass; `next build` passes.

- M10 Docs: README (setup on Windows / macOS / Linux, commands, demo steps, live AI), `docs/ARCHITECTURE.md` (Mermaid diagrams, module map, clinical notice), `docs/APPLINK.md` (every API used, mock vs live, the `TODO(applink-docs)` list, open questions for Applink, deployment notes), `docs/DEMO.md` (six scenarios, two-minute video script).

- M11 Stretch (part): signals: anonymised case counts per symptom, this week vs the 4 weeks before and by union (`GET /signals`, dashboard Signals tab). The landing page's pointer-tilt phone covers the "3D phone" item without React Three Fiber.

- Live Applink client brought in line with hSenid's published Applink contracts (Applink skill, catalog v1.0.0): correct request bodies and `tel:880…` addressing, subscription status through `getSubscriberChargingInfo`, the ৳10 review fee as a two-step CaaS charge (`charges` table, `PAY <OTP>` from the village doctor, settled by the charging notification), new webhooks `/applink/subscription/notify` and `/applink/caas/charging-notification` (replacing `/applink/notify`), `applicationId` check and `requestId` de-duplication. Checked against the skill's validating mock Applink: 21 requests, none rejected; success, failure and unexpected-shape responses all handled. Scenarios 2 and 5 include the PAY step. 129 tests.

- Applink made real (AppQuest 2.0 rules): `APPLINK_PASSWORD` renamed to `APPLINK_API_KEY` everywhere; `/applink/notify` accepts either real notification; live-client tests run scenario 2 (AMBER, with the CaaS review fee) and scenario 5 (Kemon Achen: consent OTP, Flash SMS reminders, check-ins, alerts, summary, USSD) against hSenid's validating mock Applink, with every request checked against the published contract (`backend/tests/test_live_applink.py`). These tests found two live-only bugs, now fixed: patient OTP replies had to be exactly 4 digits (Applink's are 6), and the SMS keyword Applink puts in front of every MO SMS would have broken every command (new `APPLINK_SMS_KEYWORD`). Live mode now refuses the demo reset and refuses to start, rather than wipe the data, if the database schema is outdated. New docs: `docs/GO_LIVE.md`, `docs/APPLINK_EMAILS.md`; README "Tools and disclosure". 135 tests.

## Next
- Live LLM provider switch in the dashboard and a Bangla-script replies toggle (stretch, not started).
- Team tasks under "Needs the team".

## Decisions
- **Production pass, 2026-12-13:**
  - Sign-in is a 6-digit code sent as an ordinary SMS through Applink (Applink's OTP API is for subscription consent). No email/password fallback.
  - Admins can see cases but only approved doctors can approve or escalate.
  - Webhooks: Applink signs nothing and sends the password only on the subscription notification, so SMS/USSD webhooks check the application id plus the IP allow-list; the charging notification is matched by our random transaction id.
  - Referral pages use a separate 128-bit token; the short case code stays for SMS conversation.
  - The USSD code is a frontend setting only (`NEXT_PUBLIC_USSD_CODE`): the backend never uses it.
  - Names a village doctor types in free text cannot be reliably removed before an AI call; phone numbers are.
  - The referral list covers all of Bangladesh. (A first version covered only Rajshahi district and sent any unknown union to Rajshahi Medical College Hospital, so a Barishal patient would have been told to go to Rajshahi. Replaced the same day.)
  - Referral lookup never guesses: a union or upazila name that could mean two places names no hospital, and the RED SMS then says "nikotsto Upazila Health Complex" and "Ambulance 999". Registration takes an optional upazila (`REG <name> <union> <upazila>`), and registering again corrects the place.
  - The old `facilities` database table is no longer filled (nothing read it); the referral list is read from the JSON file.
  - All registered DGDA brands that pass the safety filters were added, not a hand-picked "common" set: DGDA gives no usage data, and picking from memory would not be an official source.
  - Site URL and contact email are build-time settings (`SITE_URL`, `CONTACT_EMAIL`); no new public variables.
  - Landing Lighthouse stays at 85; restructuring the landing effects to reach 90 risked the look the brief said to keep.
  - Preview servers ran on ports 3001/8001 because 3000/8000 were held by processes started outside this session.
- Python deps managed with `uv` (`backend/pyproject.toml`, non-packaged app). Python 3.11+.
- Next.js 16 (App Router, Turbopack). Tailwind v4 tokens live in `web/app/globals.css` (`@theme`), not a `tailwind.config` file, because Tailwind v4 is CSS-configured.
- The web app proxies `/api/*` to the backend via a Next rewrite, so no CORS setup is needed.

- Rules are YAML with a tiny condition language over "facts" the engine computes (`{fact: x, gte: 1}`, `all`, `any`, `not`). No `eval`, so rules stay data, not code.
- "Child" means under 12 years for weight-based dosing; IMCI fast-breathing thresholds apply under 5 years.
- A child dose is accepted within 5% of the mg/kg range (syrup ml rounding). Suggested child syrup doses round *down* to 0.5 ml so they never exceed the max.
- When the rules correct a plan (duplicate, wrong antibiotic, bad dose) the suggested plan uses the dose table's recommended dose; AMBER cases still go to a doctor.
- Antibiotic "indication" is a small table in `doses.yaml` (amoxicillin for fast breathing; azithromycin/cipro/metronidazole for bloody stool). Anything else with an antibiotic goes AMBER.
- Facilities are SAMPLE DATA with placeholder phone numbers in `backend/data/facilities.json`.

- LLM default model is `claude-opus-5-5` (Anthropic, via the official `anthropic` SDK, effort `low` for speed). Extraction uses `messages.parse` with the Pydantic schema; text replies use server-side refusal fallbacks (`fallbacks: "default"`). OpenAI and Gemini are thin HTTP calls with guessed default models (`gpt-4.1-mini`, `gemini-2.5-flash`), marked `TODO(llm-providers)`.
- The fallback extractor always runs as a cross-check. If the LLM and the keyword checker disagree on danger signs, both sets are kept and `AMBER_AI_RULE_DISAGREE` fires (or RED if a danger sign is present).
- RED replies always use the fixed template (fastest, no LLM wording risk).
- Replies never name a drug the rules removed, even to say "don't give it", because the output checker blocks any unapproved drug name. Corrections are phrased as "Guideline: amoxicillin".
- Referral/case codes are 5 letters (no digits), so they never trip the number check.

- RED alerts the family only when the village doctor's message contains a phone number (e.g. `baba 01710000004`): at case time Ashwas does not know the family yet. The dashboard gets a RED alert row either way. The demo scenario 3 script includes the number.
- A clarifying answer like `48` is labelled by the question it answers (`nishshash 48`) before re-extraction, and answers are placed before the original message so they are read as case data, not plan.
- A doctor's edited reply is sent as written (the doctor is the authority); the output checker only guards AI-written text. The plan items stored for Kemon Achen stay the rule-engine plan.
- On first start with an empty database the backend seeds the demo data automatically.

- `npm run dev` runs the backend without `--reload`: on Windows uvicorn's reloader also stopped the web dev server. Use `npm run dev:backend:reload` (alone) when editing backend code.
- The backend rebuilds the demo database automatically when the data model changed since it was created (demo data only; there are no migrations yet).
- UI components are custom, built to the project's own design system (button phone, SMS bubble, verdict badge). External component libraries were not needed for these motifs; Motion, GSAP, Lenis and lucide-react are used.

- Doctor "login" is a demo picker stored in the browser (localStorage); real authentication is out of scope for the hackathon MVP.
- The Kemon Achen patients list on the dashboard is added together with M7, where the data exists.

- Reminder times: once a day 09:00; twice 09:00/21:00; three times 08:00/14:00/21:00; four times 08/12/16/21. A dose with no reply 6 hours after its reminder counts as missed.
- When the demo clock jumps past several doses, only the latest is reminded; the earlier ones are marked "skipped" (not "missed"), so time jumps do not trigger false alerts.
- The "2 kharap" symptom menu goes by SMS, because push USSD (`mt-init`) may not be provisioned; the same menu is in the USSD check-in.
- The demo USSD code `*213#` is a placeholder: Applink assigns the real code.
- Weekly summaries are stored as `alerts` rows with level SUMMARY (no extra table).

- Landing page effects are written in-house (Motion, GSAP, canvas, CSS masks) to match the project design system; no external component library pieces were needed. All demo content on the page (SMS, verdicts, plan, rule text) is real engine output for the seeded scenarios.
- The Bangladesh outline in the particle map is a hand-simplified polygon (approximate, illustrative only); the lit dots are decoration, not data.
- The landing page went out in one push instead of one push per 2–3 sections.

- `muted` text is #5F6863 instead of #6B746F: the original only reaches 4.3:1 on `paper`, below the 4.5:1 the design system itself requires.

- The ৳10 review fee uses Applink CaaS as published: a one-time charge needs an OTP from the payer, so the village doctor replies `PAY <OTP>`. The fee is requested after the approved reply is sent; the reply is never held back for payment. Whether a per-case OTP is acceptable, or reviews should be covered by the subscription instead, is an open question for Applink and the team.
- The mock settles a charge as soon as the OTP is right; live mode waits for Applink's charging notification, which is the only thing that marks a fee paid.

- The Applink plugin (`/plugin marketplace add …`, `/plugin install applink@applink`) can only be installed by typing those commands in Claude Code; the same skill content was installed from the repository into `~/.claude/skills/applink` and used from there.
- hSenid's Applink skill (and its mock server) is proprietary, so it is not copied into this repo. The live-client tests look for it in `~/.claude/skills/applink` or `APPLINK_MOCK_DIR` and skip with a clear reason when it or Node.js is missing.
- The mock always echoes its sample `externalTrxId`, so a mismatched echo on CaaS OTP generation is now logged instead of failing the charge. It stays safe: settlement matches our own `externalTrxId`, so a mismatched charge could never be marked paid.
- `/applink/notify` is kept as one URL for both notifications (told apart by `externalTrxId` vs `subscriberId` + `status`), next to the two specific routes, so either portal setup works.
- Team FOUR04 (4 members), track Inter-University, application name Ashwas are filled into `docs/APPLINK_EMAILS.md`. The repository is public, so members' emails and phone numbers are kept only in a local, git-ignored copy (`docs/APPLINK_EMAILS.local.md`, listed in `.git/info/exclude`).
- `APPLINK_APP_ID` and `APPLINK_API_KEY` come only from `.env`. The app is not approved yet, so mock stays the default; with `APPLINK_MODE=live` and an empty or `<…>` placeholder value, the backend refuses to start and names the missing value, so placeholders are never sent to Applink.

## Needs the team
- An LLM API key in `.env` (`ANTHROPIC_API_KEY` preferred) to try live mode. Without it everything runs in fallback mode.
- A qualified doctor must verify every clinical number and statement in `backend/data/rules/*.yaml` against Bangladesh national guidelines and WHO IMCI. All are demo placeholders.
- 14 rows of `backend/data/drugs.csv` are still `verified=false` (see docs/DATA_SOURCES.md).
- Call to confirm the phones in `backend/data/facilities.json` (Rajshahi district, from the DGHS registry).

- Before going live on Applink: work through "Still to do before going live" in docs/APPLINK.md (STOP / UNSUB handling, OTP rate limiting, persistent callback de-duplication, a first manual call with the real credentials).
- SP account `ashwas` registered at user.applink.com.bd by the team lead (phone verified by OTP); profile completion and approval pending. Approval emails (`docs/APPLINK_EMAILS.local.md` on the lead's machine, `docs/APPLINK_EMAILS.md` in the repo) still need: the SMS keyword, and Banglalink test numbers (only the lead's number is Banglalink). Server IP and domain come later. After approval, put the applicationId and API key in `.env` and follow `docs/GO_LIVE.md`.
- Add sources for the landing page figures (495,000 village doctors; 145,000 formal health workers; about 7 physicians per 10,000 people). They come from the project brief.

## Blocked

## Known issues
- A doctor's edited reply is sent as written, and the stored plan stays the rule-engine plan. Since the 2026-12-13 review, Kemon Achen is not offered for an edited case and `KA` is refused for it, so reminders can never follow a plan the doctor changed. Proper fix later: let the doctor edit the plan items in the dashboard.
- `/demo/reset` drops and recreates the sandbox tables; a `/try` page polling at that moment gets one 500. Sandbox only; harmless but noisy if two people press "Start over" together.
- The in-memory rate limiter counts per process; with several API workers the limits are per worker.
- The Bangladesh outline on the landing page is approximate (illustration only).
