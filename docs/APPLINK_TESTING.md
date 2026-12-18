# AshwasBD limited testing on Render

Use a separate test service or deliberate test deployment with synthetic data.
The production startup and clinical sign-off requirements still apply to a real
launch. Supply these variables in the Render service environment.

| Variable | Value |
| --- | --- |
| APP_ENV | sandbox |
| APPLINK_MODE | live |
| APPLINK_TESTING | true |
| APPLINK_APP_ID | APP_019322 |
| APPLINK_API_KEY | Private key issued for this application |
| APPLINK_SMS_KEYWORD | ashwashealth |
| FIXIE_URL | Authenticated proxy URL from the Fixie dashboard |
| APPLINK_TEST_NUMBERS | Comma-separated numbers approved for this app |
| APPLINK_ALLOWED_IPS | Applink's confirmed inbound callback source IPs |
| DEMO_TIME_ACCELERATION | false |
| SITE_URL | Public HTTPS frontend origin if using referral links |
| APPLINK_OUTBOUND_ONLY | Optional manual pause. Carrier testing pauses callbacks automatically when APPLINK_ALLOWED_IPS is empty. |
| DATABASE_URL | The carrier login from .env.carrier, with sslrootcert=/app/supabase-ca.crt |
| ASHWAS_FIELD_KEY | The key from .env.carrier (never the backup key) |
| SKIP_MIGRATIONS | true, because the carrier login cannot change tables |
| EMBEDDED_WORKER | true only if there is no separate worker service |

Fixie's IPs belong in Applink Allowed Host Addresses. Use Applink's own
callback source IPs in APPLINK_ALLOWED_IPS and verify the server's trusted
proxy configuration. They serve different directions of traffic.

The test mode disables the simulator, automatic reminder scheduler, USSD and
CaaS. It permits SMS and OTP requests to test numbers and subscription status
lookup. If Applink masks the inbound subscriber address, confirm the test
identifier with support before using it. The number check rejects unknown
sender identifiers.

Once configured, check /status, then test a single synthetic SMS from the
approved SIM. Verify one reply and the carrier result code. Then test OTP and
subscription notifications on the same approved number. Payment settlement
requires a separate review and an expressly authorized debit test.

## Activating a test number (E1365)

Applink only delivers SMS to numbers registered with the app. A whitelisted
number that never registered gets E1365 and its status lookup says
UNREGISTERED. How it registers depends on the app's portal settings:

| App | OTP based subscription | Subscription charging | How a number registers |
| --- | --- | --- | --- |
| AshwasSMS (APP_019327, keyword ashwassms) | Yes | BDT 1/day plus applicable taxes | Show the fee before OTP. Verify activation and STOP with consenting testers |
| AshwasBD (APP_019322, keyword ashwashealth) | No (E1825) | Tk 50 a month plus VAT | Sign up as a village doctor, then reply A to the SMS from 21213 |

AshwasBD was tested on a real phone on 14 December 2026. AshwasSMS was
approved for restricted testing. Status lookup and one carrier OTP delivery succeeded. Activation, billing and handset delivery of reminders still require separate checks.

Check that the status lookup says REGISTERED, then send one SMS. Texting STOP
ends the registration. With APPLINK_SMS_KEYWORD set, every SMS that wants an
answer tells the user to send the keyword and the answer to 21213, because our
messages arrive from a sender name and cannot be replied to.

## Callbacks

For local hybrid testing set CARRIER_WEB_URL=http://127.0.0.1:8361 in web/.env.local
and run `npm run dev:hybrid` from the repository root. The website defaults to
the demo API on 8360. Switching to Live testing reloads the page and uses the
restricted carrier API on 8361 with a separate session. Keep credentials in
.env.carrier only. A green readiness probe checks routing and database access.
It cannot verify a carrier debit, callback delivery or handset receipt.
The legacy APPLINK_FREE_REGISTRATION_CONFIRMED flag enables paid registration.
Each new subscriber needs their own informed consent. Do not use the public
demo to enroll real people.

AshwasSMS sends its callbacks to https://ashwas.vercel.app/live-api/applink/...
Set LIVE_BACKEND_URL in the Vercel project to the live test server and
redeploy: Next.js then forwards only /live-api/applink/* to it. Without that
variable the path does not exist.

## Supabase environments

The existing project has three private schemas. The demo uses ashwas.
Restricted testing uses ashwas_carrier. Public deployment uses ashwas_production.
Each has a different login. Never reuse the demo or admin URL on Render.

From backend, set ASHWAS_PROFILE to carrier or production in a fresh shell
before running python -m app.db.snapshot --drill. Unset it afterwards.
The two local .env profiles contain database and encryption secrets. Keep
secure recovery copies separate from the encrypted snapshots. Neither file
belongs in Docker, Git or frontend settings. One-off backup drills do not
schedule future backups. The provisioning command is for new empty schemas
only. Future migrations must use an owner connection scoped to the intended
schema, since runtime users cannot perform DDL.

For Render, supply the carrier DATABASE_URL with sslrootcert=/app/supabase-ca.crt
instead of the Windows path, keeping sslmode=verify-full. Use the matching
ASHWAS_FIELD_KEY. Never upload the backup key. Run one python -m app.worker
with the same carrier settings for scheduled reminders. Verify the restricted
testing flag and check that the simulator is unavailable before testing.

From backend, python -m scripts.check_carrier exercises a fresh unused carrier
schema with synthetic identities and mocked provider transport. It rolls back
the transaction. Sequence values can still advance. It cannot prove delivery.
