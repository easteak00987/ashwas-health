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
| APPLINK_OUTBOUND_ONLY | true until Applink confirms its callback IPs, then remove it |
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

Applink only delivers SMS to subscribers of AshwasBD. A whitelisted number
that has never subscribed gets E1365 and its status lookup says UNREGISTERED.
There are two ways to subscribe it, and both start the Tk 50 monthly
subscription on that SIM:

1. From the phone: send the keyword ashwashealth to 21213 and accept.
2. From the web: sign up as a village doctor on /vd. In live mode an
   unsubscribed number gets Applink's own OTP instead of our sign-in code,
   and verifying it is the opt-in. Already subscribed numbers keep the
   normal sign-in code.

Check the status lookup says REGISTERED, then send one SMS. A village
doctor ends the subscription by texting STOP.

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
