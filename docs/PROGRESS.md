# Progress

## Servers kept awake (2026-12-19)

- Render free web services sleep after 15 idle minutes and take 30 to 60 seconds to wake. A `pg_cron` job in Supabase (`ashwas-keep-awake`, every 10 minutes) calls `/status` on both servers through `pg_net`, which also keeps the database active. Nothing new to sign up for.
- The temporary GitHub Actions health check was removed: GitHub ran it 4 times in 16 hours instead of every 5 minutes, so it could not keep anything awake.

### Decisions
- Render gives 750 free instance hours a month per workspace; two always-awake servers need about 1,490. Both stay awake until 31 December (about 610 hours left to use). From 1 January the job keeps only the demo server (`ashwas-api`) awake, because the public site uses it by default; the live server then wakes on the first request (about 30 seconds), and its reminder worker runs only while awake.

### Needs the team
- Before January, decide which server matters more after the hackathon, or move one to a paid instance. To change the job: `select cron.unschedule('ashwas-keep-awake');` in the Supabase SQL editor, then schedule a new one.

## Full flow on the real network, and live mode on the public site (2026-12-18, night)

Done
- One real SMS case ran end to end on three whitelisted SIMs (22:14 to 22:31): case from the village doctor, GREEN with the correct Napa dose, `KA <patient> <family> Rahima`, patient consent by code (22:25:43), `DISP OK` and the prescription record, then a check-in answer of chest pain sent RED to the village doctor with the nearest Upazila Health Complex and 999, and the family alert went out (22:31).
- The button-phone flow was recorded on the SIM ending 0166: `START ashwassms`, reply A, then a case answered GREEN by SMS.
- Live mode on https://ashwas.vercel.app works: `CARRIER_WEB_URL` was missing on Vercel, so the "Try live SMS" switch was off. It is now set to the `ashwas-live` server and production was redeployed. `/carrier-ready` returns 204.
- README rewritten as the project's front page: live links, roles, architecture, API, setup, tests and docs.

Decisions
- Applink returned E1351 on `/otp/request` for the patient during `KA`. The existing fallback (subscription check, then our own consent code by SMS) handled it and consent succeeded; no code change.
- The public site keeps demo mode as the default. Live mode is opt-in from the header and only works for whitelisted SIMs.

Needs the team
- Callback IP allow-list: Applink publishes no callback IPs. Testing accepts callbacks by app ID and whitelisted sender; production startup refuses to run without `APPLINK_ALLOWED_IPS`. Ask Applink for its callback IPs before a public launch.
- Timed Flash SMS reminders (dose hours 8, 12, 16, 21) have not yet been seen on a real handset; check the next one.
- No footage exists of the patient's (0211) or family's (1994) phone for the full flow; screenshots would complete the video.

## Live Applink end to end (2026-12-18)

Done
- Live test server `ashwas-live` on Render (free plan, real Applink, restricted to the six whitelisted SIMs). Vercel forwards Applink callbacks through `/live-api/applink/*` via `LIVE_BACKEND_URL`.
- Web sign-up by Applink OTP worked on the SIM ending 1994; button-phone sign-up (`START ashwassms`, reply A, then `ashwassms REG <name> <union> <upazila>`) worked on the SIM ending 0166. Applink reports both REGISTERED.
- Fixed: OTP codes were limited to 6 digits, but Applink sends 5. Inputs and the API now accept 4 to 8 digits.
- Fixed: a second OTP is no longer requested while one is still valid, and a failed OTP now says so (with the SMS route) instead of a misleading "reply A".
- Incoming SMS during carrier testing no longer needs an IP allow-list; only our app ID and whitelisted senders are accepted.

Decisions
- Applink does not forward SMS from numbers that have not joined. Button-phone users join with `START ashwassms` first, then `REG`.
- The first charge is Tk 1.39 a day including tax; a SIM without that balance stays at INITIAL CHARGING PENDING.

Needs the team
- Change the Applink portal welcome text, which still says "free registration".
- The SIM ending 0211 is blocked from new OTPs (E8405) after an unverified code; use START ashwassms for it.
- Send `STOP ashwassms` to 21213 from test SIMs that should stop paying.
- E8405 (not in Applink's published codes): Applink refuses a new OTP while its earlier one for that number is open. Observed blocked 6 to 8 minutes after the first code and clear again within 2 hours 20 minutes. The site now reopens the earlier code on E8405, so the SMS the user already has still works. Ask Applink how long an OTP stays open.

## Bangla website and Bengali SMS (2026-12-18)

- The website switches between Bangla and English from the header (also in the account panel). The choice is saved in the browser; on a first visit a Bangla browser gets Bangla. Bangla text uses Hind Siliguri.
- Translated: landing page, header, sign-in, account panel, patient, family, village doctor (`/vd`) and the `/try` simulator chrome. All text is in one typed dictionary, `web/lib/dict.tsx`. Nothing is translated by AI.
- Patients and families can choose Bangla-script SMS: send `BANGLA`, `BANGLISH` or `ENGLISH`, or use USSD option 8. Templates are in `backend/app/kemon_achen/messages.py`. Medicine names, doses, readings, phone numbers and commands are copied in unchanged.
- Bengali digits (০-৯) work in SMS, USSD, phone numbers, sign-in codes and web forms. They are converted before parsing, so `০১৭...` and `017...` are the same person.
- The USSD root menu now follows the agreed order: 1 my medicines, 2 taken, 3 how are you, 4 BP/sugar, 5 family help, 6 nearest hospital, 7 subscription, 8 language, 0 exit.
- `/try` has scenario 8, which plays the Bangla SMS flow.
- The LLM is unchanged: prompts, extraction, rules, doctor summaries and village-doctor replies are untouched, and free-text replies reach the AI as typed. The village doctor and the dashboard always get Banglish.

### Decisions
- Default SMS language stays Banglish. Bangla script is per phone and opt-in.
- Bangla SMS is on in the sandbox only. Applink documents encodings 0, 240 and 245 and nothing for Unicode, so in live mode Bangla falls back to Banglish until Applink confirms (`APPLINK_UNICODE_SMS`). USSD in live mode stays ASCII.
- Bengali SMS is counted as UCS-2 (70 characters, 67 per part).
- Bangla website text uses 0-9 digits, so numbers, doses and phone numbers read the same in both languages.
- The MBBS doctor dashboard and admin pages stay in English for now (clinical staff). Scenario notes in `/try` stay in English.
- The language preference lives in the browser, not on the server account.

### Needs the team
- A native speaker, and a doctor for the clinical lines, should review every Bangla string in `web/lib/dict.tsx` and `backend/app/kemon_achen/messages.py`.
- Ask Applink whether Bangla (Unicode) SMS is delivered, how it is billed per part, and which encoding value to send.

## Premium pass: dark mode, shrinking hero, hold to confirm (2026-12-18)

- **Dark mode** on the app pages (doctor, village doctor, Try it, family, patient, admin): a sun/moon button in the header; the new theme bleeds out from the button like ink over 1.4 s (a ragged clip-path over a View Transition; idea and easing after Codemure's MIT-licensed Ink Bleed theme changer, without its page capture and WebGL), instantly with reduced motion. The choice is saved and applied before first paint, so there is no light flash. Default stays light. 
- **Shrinking hero** on the landing: the night hero settles into a rounded card as you scroll (CSS scroll timeline; static with reduced motion or in browsers without scroll timelines).
- **Gliding nav pill**: the header highlight slides to the link under the pointer or keyboard focus and back to the current page.
- **Hold to confirm**: actions that cannot be undone (escalate to RED, stop Kemon Achen, admin delete/reject) still ask first, and the confirm button must now be held for 600 ms while it fills; letting go early cancels. Keyboard and screen readers confirm with one press.
- **Dark palette redone** (unslop pass): warm charcoal surfaces in steps (page #161513, cards #1c1a18, raised #2a2824, hairlines at 9%) instead of one green-black; lime is the single accent (links, labels, focus); primary buttons are off-white with dark text; handsets turn graphite so the lit phone screen is the bright moment; "taken" stays semantic green.
- **Fewer boxes**: the Try it case library and scenario player, and the patient and family sections, are open sections divided by hairlines instead of cards. The family week grid and the reply bubble stay as cards.
- **Night mode on the landing too**: the switch sits in the landing menu; light sections turn warm charcoal, the dark sections stay, and the phone screens keep their lit LCD look.
- Fixed: the family week grid used the dose time as a React key, which clashed when two doses share a time.

### Decisions
- References reviewed: codemure.com (dark hero, numbered process; no dark/light switch on the site), the codemure burn-or-shred repo (no license, so no code was taken; only the hold-to-confirm idea), and three reels (@kopp hero reveals, @thedzianis effects, @2.bhai.in.ai effects). Decorative effects (cloth, glass shatter, ripple, burn, book flip, photo trail, particle vortex) were left out: they do not fit a medical service for village doctors.

## Patient web page: phone and web give the same records (2026-12-18)

- **`/patient`** (new): a Kemon Achen patient signs in with the number the village doctor enrolled (same code sign-in as everyone else; only numbers that agreed by OTP can sign in). The page shows today's doses with **Mark taken**, **I feel fine / I feel unwell** with the follow-up options, a **BP or sugar reading** form, their medicines, recent check-ins and readings, and **Stop my reminders**.
- **Same logic as SMS**: every button calls the code the SMS replies use (`kemon_achen.answer`, `record_vital`, `stop`), with the same rules, alerts and replies. A follow-up question asked on the web can be answered by SMS and the other way round (one shared question state). "Mark taken" names the exact reminder, so a dose already confirmed by SMS or another tab is not counted twice.
- **Access**: a patient sees only their own record (404 for anyone else's), cannot open the doctor queue, and actions are refused once Kemon Achen is stopped (history stays visible). Actions are rate-limited per patient because they can text the family and village doctor.
- **Motion**: the dose count rolls like an odometer, Mark taken turns into a spinner and then a tick that draws itself; all static with reduced motion. The family view uses the same odometer.
- Checked: 285 backend tests (5 new in `test_patient_web.py`), ruff, offline evaluation (`red_misses: []`), lint, typecheck, `next build`; in the browser with scenario 5: sign-in as Rahima, Mark taken, the daily BP question, a RED BP reading, and the phone layout at 375 px.
- No database schema change (`users.role` is a free text column; the new role is `patient`).

### Decisions
- From the master plan, today's slice is the patient web account only. Supabase Auth, email or Google login, a second live server, pricing tiers, structured plan edits and the other dashboard additions are not started: they cannot be built and verified before the 18 December deadline without risking the working demo.
- Patients cannot change their number on the web yet (the number is their identity in Kemon Achen); the village doctor re-enrols them.
- The `codex/ashwas-sms-testing` branch (14 December) is older than `main` and its Applink changes are already in `main`; it was left as is, not merged.

### Needs the team
- AshwasSMS (APP_019327): approved on 17 December with subscription charging BDT 1/day. Applink sent the API key on 18 December and said charging cannot be fully free (one of SMS, CaaS or subscription must charge). **Decision (18 Dec): we keep Tk 1 a day as the business model.** Every number that receives Ashwas SMS (village doctor, patient, family) subscribes for Tk 1 a day (about Tk 30 a month), confirmed by Banglalink's code, cancelled with STOP. The Tk 10 CaaS review fee stays in the code but is untested on this app. The website and sign-in show the charge before a code is sent.
- The key is in the git-ignored `.env.carrier` and `handoff/render-live.env`, which also now set `APPLINK_FREE_REGISTRATION_CONFIRMED=true`. Despite its name, that flag now means "the Tk 1 a day charge is accepted, registration may proceed". The Render live service needs the same values set by the team. Subscribe only the team's own whitelisted SIMs.
- The demo backend on Render must be redeployed (Manual Deploy) for `/patient` to work on the public site; Vercel deploys the page itself from `main`.

## Doctor and village doctor talk before a decision (2026-12-14)

- **Ask before deciding**: on an AMBER case the MBBS doctor can ask the village doctor a question. It goes by SMS; the village doctor replies `<CASE CODE> <answer>` from any phone, and the answer appears in a conversation thread on the case, with a notification. Asking takes the case, so two doctors never work on it at once, and the 30-minute overdue warning stops (the wait is now on the village doctor).
- **The doctor's own plan**: the doctor either approves the rule engine's draft or writes their own plan in prescription shorthand. The AI rewrites it in plain Banglish (BD becomes "din e 2 bar"). A checker refuses any rewrite that adds, drops or changes a medicine or a number; then the doctor's words go as written. The AI gets no names or codes.
- **Notifications**: new AMBER cases, new RED cases and village doctors' answers pop up at the top right of the dashboard, and as desktop notifications when the doctor allows them and the tab is in the background. A RED case pulses red; the village doctor's phone in the simulator glows red with a "Refer now" strip.
- **Admin**: the existing admin page (doctor approval, patients, audit) now shows each doctor's reviews and the amount owed to them, and every village doctor with subscription, case counts and last case.
- **Village doctor learning**: when a doctor approves the rules' correction, the village doctor also gets a one-line lesson SMS (`Ashwas CODE shikkha: ...`) with its guideline. Lessons are fixed text in `backend/data/rules/lessons.yaml`, not AI output. The admin page shows, per village doctor and topic (antibiotic choice, dose, same medicine twice, clashing medicines), how many plan mistakes the rules found, and how many later cases where the same mistake was possible had a right plan. Only mistakes in the village doctor's plan count; danger signs, pregnancy, young infants and new long-term illnesses come from the patient and are never counted. RED cases are left out.
- No database schema change: nothing to migrate on Supabase.

### Decisions
- **No area-bound doctors.** The queue stays shared nationwide: a Dhaka doctor can answer a Barisal case. Rural districts have the fewest MBBS doctors, so limiting a case to local doctors would make it wait longest exactly where help is scarcest. Advice needs no proximity; the referral facility already comes from the patient's union.
- **No fixed village doctor to MBBS pairing.** One busy or absent doctor would block every case of that village doctor. Continuity comes from the case instead: once a doctor asks or decides, the case is theirs.
- **No direct doctor to patient contact.** Applink has no voice API, and the village doctor is the one with the patient. The doctor asks the village doctor.
- **Money**: the village doctor pays the existing ৳10 Applink charge per doctor-reviewed case (they already charge their patient a visit fee). Of it, ৳7 is owed to the reviewing doctor and ৳3 stays with the platform, plus the village doctor's ৳50 monthly subscription. Doctors pay nothing to join: they are the scarce side. Payouts are outside Applink (monthly bKash or bank transfer by the team); the admin page shows what is owed.

### Needs the team
- A doctor must check the lesson texts in `lessons.yaml`, like every rule.
- Decide the doctor share (৳7 of ৳10 is our proposal) and how payouts are made.
- Doctor duty hours are not modelled; the 30-minute overdue warning covers no one being online.

## Outbreak signals, patient check-ins and a logic review (2026-12-14)

- **Outbreak signals** (`app/signals.py`): a union is flagged when a symptom's count in the last 7 days is far above the weeks before (EWMA), the symptom is a bigger share of all cases than before (so more village doctors joining is not an outbreak), and, once 3 years of data exist, above the same weeks in earlier years. Resent SMS count once. Village doctors in the union get one SMS per symptom per 7 days. Sandbox visitors only see their own cases. Backtest on OpenDengue V1.4 Bangladesh monthly counts 2013-2026: 6 of 7 epidemic years flagged, 1.7 months before the peak on average, no alarms in the other 7 (`scripts/backtest_signals.py`; the data is downloaded, not committed).
- **Kemon Achen by SMS**: after `3`, one question a day that fits the patient's medicine (BP, diabetes, fever/infection), with danger answers going RED; `OSHUDH` and `MENU` commands; `OXY 95` and `JOR 101` readings with rules (SpO2 below 90 RED, 90-93 AMBER, 103 F or more AMBER); AMBER readings tell the patient to rest and measure again, with 16263 and 999.
- **Logic gaps fixed**: an unanswered clarifying question no longer swallows the next patient's case (closed after 2 hours); an AMBER case unreviewed for 30 minutes tells the village doctor once which danger signs mean refer now; missed doses are marked only from 8 am to 10 pm, so families are not woken at night; the site no longer claims USSD works today.

### Needs the team
- A doctor to check the new check-in questions, which answers count as danger, and the SpO2 and temperature thresholds.
- Phone numbers of upazila health officers, so outbreak signals can reach them too.
- Confirm 16263 (Shasthyo Batayon) is the right number to give patients.

## Unknown cases and the AI safety net (2026-12-14)

Problem found: when a case matched no rule, the engine answered GREEN. Complaints outside the 19 known symptoms (red eye, leg swelling, weight loss) were dropped before the rules saw them, so "not recognised" looked like "fine".

Fixed with two layers, both of which can only make Ashwas more careful:
- **AMBER_UNRECOGNISED** (works without AI): no recognised symptom or danger sign, or a complaint outside the rules, sends the case to the MBBS doctor.
- **AMBER_AI_CONCERN** (live AI only): the reading step (prompt `extract_v2.txt`) may add a one-line concern, for example "abdominal pain for 10 days". That raises GREEN to AMBER, and the doctor sees the reason in the summary. It can never lower a verdict, and it never appears in the SMS.
- Complaints outside the symptom list are kept as `other_problems` and shown to the doctor.

Checked: 230 tests (8 new); the 162-message library still catches every RED with no GREEN raised; live gpt-6-luna flagged all four unknown test cases and left the normal fever case GREEN. Both rules need the doctor's sign-off like every other rule.

## Applink portal (2026-12-14)

- Service provider account approved, with SMS, USSD, CaaS, Subscription and Downloadable enabled.
- The Ashwas app is created in the portal as a **draft** (app ID in the local `.env`): Banglalink, with the SMS, USSD, CaaS and Subscription APIs. Allowed hosts are the team lead's current home IPs, for testing only; the team lead's Banglalink number is whitelisted.
- The draft stops at the Settings step: it needs public HTTPS URLs (SMS receiving URL, USSD URL, subscription and charging notification URLs) and an SMS sender name. Ashwas has no server yet, so these wait for the VPS in `docs/DEPLOY.md`. The allowed host IP must then be changed to the VPS IP.
- The portal turns on **advertisements** and **number masking** for the app, and the SP can't change them. Ads could push replies past one SMS. With masking, a patient's reply arrives from a masked ID that does not match the number the village doctor enrolled, so Kemon Achen replies would not be matched. Ask Applink to turn both off for Ashwas.

## AI knowledge, evaluation and follow-ups (reviewed 2026-12-14)

Added: guideline citations from the WHO IMCI chart booklet, few-shot examples from a 162-message case library, a per-case decision trace for doctors and admins, an offline RED-recall gate in CI, a case-library report (/try/ai-report, /admin/ai), doctor-ordered BP/HbA1c follow-ups (`RESULT <code> <report>`), a rising-trend alert and an unusual-cluster flag in Signals.

Checked: rule files only gained `source_passage` links (no number, verdict or condition changed); the AI still only reads and writes text, the reply checker still blocks unapproved numbers, and the doctor summary no longer calls the AI. 218 tests, ruff, offline evaluation (68/68 RED caught), lint, typecheck, build, the six scenarios and axe on the new pages pass.

Changed in review: `passages.jsonl` cut to short quotes (the booklet is all rights reserved and the repository is public); two off-scale text sizes; skip-link target on the report page.

Provider order (decided 2026-12-14): OpenAI `gpt-6-luna` answers first; when OpenAI's daily limit is reached (our `LLM_RPD_OPENAI` cap, or OpenAI's own out-of-quota reply) Gemini takes over, and OpenAI is tried again an hour later. Set with `LLM_PROVIDER=openai` and `LLM_FALLBACK=gemini`. Free-tier Gemini is never used outside the sandbox, so in production the rules-only reader takes over instead.

Needs the team:
- **WHO booklet rights.** Confirm the short quotations are acceptable, or ask WHO for permission.
- **Gemini free tier** is used only in the sandbox (Google may use free-tier data); production needs a paid key with data terms checked.
- **LLM_RPD / LLM_RPM** (default 20 a day, 5 a minute) cap the Gemini and OpenAI calls per process; raise them for production.
- **Default model names:** `gpt-6-luna` (OpenAI) and `gemini-3.5-flash-lite` (Google) both confirmed with live calls on 2026-12-14.
- **Trend alert** is on in the sandbox only; production needs a doctor to sign off the thresholds (`TREND_SIGNED_OFF`, `TREND_BP_DELTA`, `TREND_SUGAR_DELTA`). The Signals cluster flag is always on but only marks a union in the dashboard.

## Final audit (2026-12-13)

Every item of the final audit checked by code, a test, or a measurement at 360/390 and 1440 px. Commits: Security audit, Product features, Design rules, Launch checks.

| Item | Status | What changed | File |
|---|---|---|---|
| A1 Every route needs a session | already fine | Test walks every route without a session; anything not on an explicit public list must answer 401/403 | backend/tests/test_security.py |
| A2 Record-level access (IDOR) | already fine | Tests: family A cannot read or change family B's patient (URL and body ids), pending/rejected doctors, double approve → 409 | backend/tests/test_security.py |
| A3 Admin protected on the server | fixed | /admin is now checked in a server layout before any markup or data is sent | web/app/admin/layout.tsx, web/components/AdminGate.tsx |
| A4 No field tampering | already fine | Explicit Pydantic bodies; test sends role/status/approved/bmdc_verified/doctor_id and they are ignored | backend/tests/test_security.py |
| A5 Trim API responses | fixed | Patient, family, alert and doctor phones masked (017••••0101); /audit no longer returns detail; audit summaries masked | backend/app/api.py |
| A6 Inputs validated | fixed | Code must be exactly 6 digits; phone, BMDC, length and body-size checks tested; no dangerouslySetInnerHTML, no raw SQL with user input | backend/app/api.py |
| A7 Sessions | fixed | New session id on every sign-in and the old browser session deleted (fixation); cookie flags and logout tested | backend/app/auth.py |
| A8 OTP abuse | fixed | Global hourly code limit with an alert log line, on top of per-number and per-IP limits; optional Cloudflare Turnstile on sign-in | backend/app/auth.py, web/components/SignIn.tsx |
| A9 Webhooks | fixed | Constant-time compares and IP allow-list already held; refusals are now logged with path and IP only | backend/app/api.py |
| A10 Debug off in production | already fine | Test: no /docs, /openapi.json, /redoc or /demo in production; errors carry no stack trace | backend/tests/test_security.py |
| A11 Secrets | already fine | gitleaks over all history: no leaks, nothing to rotate; NEXT_PUBLIC_ values are public by design | - |
| A12 Dependencies | already fine | npm audit 0, pip-audit none; depcheck findings are tooling false positives (axe-core kept for the local audit script) | - |
| A13 Logs | already fine | All log lines pass the masker; no message text or health details logged | backend/app/logs.py |
| A14 Admin actions logged | already fine | Approve/reject/delete write who and when; test added | backend/tests/test_security.py |
| A15 Attacker review | fixed | Written | docs/SECURITY_REVIEW.md |
| B1 Delete my data | fixed | Family: stop reminders (confirm) and delete account; patient SMS STOP then MUCHUN deletes; admin can delete a patient's data; doctor can close account | backend/app/privacy.py, web/app/family/page.tsx, web/components/ui.tsx |
| B2 Change phone number | fixed | Account panel confirms the new number with a code | backend/app/api.py, web/components/ui.tsx |
| B3 Doctor onboarding | fixed | Pending screen says what happens next; SMS on approval or rejection | web/app/doctor/page.tsx, backend/app/api.py |
| B4 Loading states | fixed | Card-shaped skeletons for queue, case, family, admin, referral | web/components/ui.tsx |
| B5 Empty/error/success states | already fine | Every list has an empty state with a next step; errors use role=alert next to the form | - |
| B6 Clickable phone numbers | fixed | Hospital numbers are tel: links on the referral page, doctor view and in SMS bubbles; big 'Emergency? Call 999' button | web/app/r/[code]/page.tsx, web/components/SmsBubble.tsx |
| B7 Print view | fixed | A4 black-on-white print styles for the referral page and approved cases | web/app/globals.css |
| B8 Copy buttons | fixed | Copy with a 'Copied' tick for case and referral codes | web/components/ui.tsx |
| B9 Queue search and filter | fixed | Search by case code or union, filter by verdict; 'Waiting X' on pending cases | web/app/doctor/page.tsx |
| B10 Sticky header and skip link | fixed | Header shows 'AMBER: N waiting for review'; skip-to-content link on every page | web/components/AppHeader.tsx, web/app/layout.tsx |
| B11 FAQ | fixed | Five expandable questions, matching /privacy and /terms | web/app/page.tsx |
| B12 Confirm only irreversible actions | fixed | Confirm on delete account, reject doctor, escalate, stop reminders; Approve is one click and says 'Approve and send to <name>' | web/components/ui.tsx |
| B13 Last updated dates | already fine | LegalPage shows the date | web/components/LegalPage.tsx |
| B14 Error monitoring | fixed | Sentry backend and frontend behind SENTRY_DSN / NEXT_PUBLIC_SENTRY_DSN, no PII, scrubbing before_send; tests | backend/app/logs.py, web/components/ErrorMonitor.tsx |
| B15 Analytics | fixed | Plausible behind NEXT_PUBLIC_PLAUSIBLE_DOMAIN, public pages only | web/components/Analytics.tsx |
| B16 CI | fixed | GitHub Actions: backend ruff + pytest, web lint, typecheck, build on push and PR; fixed the six React lint errors it would have hit | .github/workflows/ci.yml |
| C1 Alignment | fixed | Stray insets found by measuring edges: header nav and borderless Sign-out buttons now line up with the column (see C9) | web/components/AppHeader.tsx |
| C2 Meta and share image | already fine | Every page has its own title and description; share image renders; base URL from SITE_URL | - |
| C3 Animations ≥ 24 fps | fixed | 4× CPU throttle while scrolling the landing: ~99 fps, worst frame 20 ms. New-case glow moved to an opacity-only layer. Reduced motion: nothing runs. Kept: the DESIGN clip-path reveal and SVG line draws (measured fine) | web/app/globals.css |
| C4 One gray temperature | fixed | #e7ecdf SMS panels → line/50; black overlays and shadows → night | web/components/doctor/CaseDetail.tsx, landing phones |
| C5 Buttons never wrap | fixed | button { white-space: nowrap }; checked at 360 px | web/app/globals.css |
| C6 Eased gradients | already fine | No gradient fades to transparent (only dot textures and a hard-edged spotlight) | - |
| C7 Slashed zero | already fine | Was on .code and .font-mono; extended to code and kbd | web/app/globals.css |
| C8 Fade as a group | already fine | No stacked elements fade separately | - |
| C9 Highlights stick out | fixed | Negative margins so text aligns while the highlight extends past it (nav, Sign out, sign-out icon) | web/components/AppHeader.tsx, app/admin, app/family, app/doctor |
| C10 Status colours from the palette | fixed | No Tailwind red-/green- defaults; red text and filled red buttons use verdict-red-strong (palette red mixed with black) for AA | web/app/globals.css |
| C11 At most five text sizes | fixed | Every size now on the DESIGN scale; app pages use ≤ 5. Landing uses the full 7-step scale (see Decisions) | 21 files |
| C12 Focus ring visible | fixed | Lime ring on dark surfaces (landing header, dark sections, the drawn phones); green on light | web/app/globals.css |
| C13 Nothing scrolls sideways at 360 px | fixed | Long-label verdict badges could overflow; scoped nowrap to the queue card only. All pages 0 px | web/app/doctor/page.tsx |
| C14 Image swaps without a flash | already fine | No image swaps; the scroll story swaps DOM in one frame | - |
| C15 No thin small text | already fine | Nothing under 400 weight below 16 px | - |
| C16 Urgency in words | already fine | Every badge carries its word ('RED · Refer now', 'Waiting 3 min', 'No reply') | - |
| C17 svh instead of vh | fixed | Scroll story height 90vh → 90svh; no 100vh or h-screen | web/components/landing/ScrollStory.tsx |
| C18 Tinted shadows | fixed | Accent drag handle and dark toast use tinted shadows; 999 button already tinted | web/components/landing/BeforeAfter.tsx, web/app/doctor/page.tsx |
| C19 Hanging quotes | already fine | The site shows no quotations | - |
| D1 Lighthouse mobile ≥ 90 | decided: keep | Local runs 77–82 (accessibility, best practices, SEO 100). GSAP and Lenis now load after first paint. The rest is the six fonts painted in the first screen; see Needs the team | web/components/landing/gsap.ts |
| D2 Broken links | already fine | linkinator over the built site: 38 links OK; the site has no external links | - |
| D3 Contrast and axe | fixed | axe on every page and the open case and referral views at 360 and 1440 px: 0 serious. Fixed red text and the 999 button (4.37 → about 5.7) | web/app/globals.css |
| D4 Images | already fine | No raster images; icons and share images are generated | - |
| D5 Mobile menu | already fine | There is no collapsing menu: the app nav wraps, the landing hides only its in-page anchors on phones | - |
| D6 Placeholder text | already fine | None in source or rendered pages | - |
| D7 Favicon, 404, error, sitemap, robots | already fine | All return 200 (404 for unknown paths). error.tsx exists but was not triggered | - |
| D8 One call to action per page | already fine | Landing: Try Ashwas; /try: Next step; /doctor: Approve; admin approve is a per-row action | - |

### Decisions (final audit)

- **Type scale vs "five sizes".** The design system defines a 7-step scale. App pages now use at most five sizes; the landing page keeps the full scale, because cutting it would change the look the audit says to keep. Every size is on the scale.
- **Text inside the drawn button phones** (8–12.5 px) is part of the illustration and is not on the type scale.
- **verdict-red-strong.** The palette red (#D64545) is 4.37:1 on white. Red text and filled red buttons use it mixed 85/15 with black; badges, dots and borders keep the original red.
- **Village doctor price.** The landing said "about ৳50 a month", a figure nobody has confirmed. It now says pricing is announced at launch. The ৳10 review fee stays because the code charges it.
- **Stop reminders asks for confirmation.** The family cannot restart it themselves; only the village doctor can.
- **Turnstile env names:** TURNSTILE_SECRET_KEY (backend) and NEXT_PUBLIC_TURNSTILE_SITE_KEY (web). Both off when empty.
- **CSS inlining tried and reverted:** it lowered the Lighthouse score (bigger HTML, more blocking time).

### Needs a human (final audit)

- **D1 Lighthouse 90: decided 2026-12-14, keep the current score (77–82).** Reaching 90 needed a visible change (Bangla header word as an SVG, font-display optional, or a system monospace split-flap); the team chose to keep the design. Real load on a normal connection is about 0.46 s.
- Keys and settings: Turnstile keys, SENTRY_DSN, Plausible domain, SITE_URL, APPLINK_ALLOWED_IPS (see LAUNCH_CHECKLIST.md).
- An outside penetration test before real patients.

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

- LLM providers are OpenAI and Gemini, both thin HTTP calls with JSON-schema output validated by Pydantic.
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

- hSenid's Applink skill was installed locally from its repository and used as the API reference.
- hSenid's Applink skill (and its mock server) is proprietary, so it is not copied into this repo. The live-client tests look for it in a local skills folder or `APPLINK_MOCK_DIR` and skip with a clear reason when it or Node.js is missing.
- The mock always echoes its sample `externalTrxId`, so a mismatched echo on CaaS OTP generation is now logged instead of failing the charge. It stays safe: settlement matches our own `externalTrxId`, so a mismatched charge could never be marked paid.
- `/applink/notify` is kept as one URL for both notifications (told apart by `externalTrxId` vs `subscriberId` + `status`), next to the two specific routes, so either portal setup works.
- Team FOUR04 (4 members), track Inter-University, application name Ashwas are filled into `docs/APPLINK_EMAILS.md`. The repository is public, so members' emails and phone numbers are kept only in a local, git-ignored copy (`docs/APPLINK_EMAILS.local.md`, listed in `.git/info/exclude`).
- `APPLINK_APP_ID` and `APPLINK_API_KEY` come only from `.env`. The app is not approved yet, so mock stays the default; with `APPLINK_MODE=live` and an empty or `<…>` placeholder value, the backend refuses to start and names the missing value, so placeholders are never sent to Applink.

## Needs the team
- An LLM API key in `.env` (`OPENAI_API_KEY`) to try live mode. Without it everything runs in fallback mode.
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
