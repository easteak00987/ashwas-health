# Applink integration

Ashwas uses Applink (hSenid, with Banglalink) for every contact with phones. All of it goes through one interface, `ApplinkClient` in `backend/app/applink/client.py`, with two implementations:

- **Mock (`APPLINK_MODE=mock`, default):** outgoing messages go to the `outbox` table. The Try it page (`/try`) reads it and posts incoming SMS and USSD to the same webhook routes Applink would call. OTP codes are shown in the simulator. Subscriptions and charges are recorded in the database and the audit log; no money moves.
- **Live (`APPLINK_MODE=live`):** HTTP calls to `APPLINK_BASE_URL` (`https://api.applink.com.bd`) with `APPLINK_APP_ID` and `APPLINK_API_KEY` (the API key Applink emails on approval; Applink's request field for it is named `password`). Request and response fields follow hSenid's published Applink contracts (the Applink skill, `hSenidMobileCPaaS/Applink-as-a-skill`, catalog v1.0.0). The client was run against that skill's validating mock Applink in its success, failure and unexpected-shape modes: 21 requests, none rejected. Automated tests run scenarios 2 and 5 through the live client against that mock (`backend/tests/test_live_applink.py`; they skip when the mock or Node.js is missing). It has **not** run against the real platform yet (no credentials). Step-by-step switch to the real platform: [GO_LIVE.md](GO_LIVE.md).

## APIs we use

| Applink API | Ashwas uses it for | Who pays | Client method |
| --- | --- | --- | --- |
| SMS (MT, encoding 0) | Verdicts, clarifying questions, referrals, family alerts, weekly summaries | Subscriber, ৳2 per SMS | `send_sms(to, text)` |
| Flash SMS (encoding 240) | Kemon Achen medicine reminders | Subscriber | `send_sms(to, text, flash=True)` |
| SMS (MO) | Village doctor cases, `REG`, `KA`, `DISP`; patient replies `1/2/3`; family `SUMMARY` | | webhook `POST /applink/sms/receive` |
| USSD | Patient menu: readings (BP / sugar), "Amar oshudh", check-in. ASCII only; each menu billed ৳2 to the subscriber | Subscriber | `ussd_send(session, to, text, op)`, webhook `POST /applink/ussd/receive` |
| OTP | The patient's consent before Kemon Achen starts. **Consent only, never login** | | `request_otp(to)`, `verify_otp(ref, code)` |
| Subscription | Village doctors (about ৳50 / month); a family's Kemon Achen subscription for a parent | Subscriber | `subscription_status(to)` via `/subscription/getSubscriberChargingInfo` (for reconciliation, not a per-request check) |
| CaaS (charging) | ৳10 for each case an MBBS doctor reviews: `/caas/direct/debit` sends the village doctor an OTP (`P1003`), the doctor replies `PAY <OTP>`, `/caas/otp/verify` takes the money | Village doctor | `caas_start(to, amount, trx_id)`, `caas_verify(ref, otp, to)` |
| Subscriber notification | Keeps our subscription mirror current (password checked in constant time, never logged) | | webhook `POST /applink/subscription/notify` |
| Charging notification | The only thing that marks a review fee paid (`S1000` and `paidAmount` ≥ the fee) | | webhook `POST /applink/caas/charging-notification` |
| Either notification | For a portal set up with one notification URL: told apart by their fields | | webhook `POST /applink/notify` |

Contract details the code follows: every request value is a JSON string; success is `statusCode` `S1000` in an HTTP 200 body, except CaaS OTP generation, where `P1003` (OTP sent, nothing paid) is the expected answer; `version: "1.0"` only on SMS and USSD send; addresses are `tel:8801…` (local `01…` numbers are converted at the boundary, masked ids pass through unchanged); SMS encodings 0 (text) and 240 (Flash); USSD screens are ASCII with encoding 440; the server IP must be allow-listed (`E1303`). Each charge's `externalTrxId` is stored in the `charges` table before Applink is called, and a failed OTP is retried against the same reference, never by starting a new charge. Inbound callbacks are checked for our `applicationId` (live mode) and de-duplicated on `requestId`. Applink delivers MO SMS with the keyword in front; set `APPLINK_SMS_KEYWORD` and it is stripped before the message is read. Patient OTP replies of 4 to 8 digits are accepted (Applink's OTPs are 6 digits).

## Mock vs live

| | Mock | Live |
| --- | --- | --- |
| Outgoing SMS / USSD | `outbox` table, shown in `/try` | HTTP to Applink |
| Incoming | `/try` posts to the webhooks | Applink posts to the webhooks |
| OTP | Code generated locally, shown in `/try` | Applink sends the code |
| Subscription | `subscriptions` table, auto-active | Applink subscription status |
| CaaS | Audit log entry only | Real charge |
| Push USSD (`mt-init`) | Refused unless `APPLINK_USSD_PUSH_ENABLED=true` | Only if provisioned |

The webhooks accept both the field names we expect from Applink (`sourceAddress`, `message`, `sessionId`; `tel:880…` numbers are converted to `01…`) and the simulator's (`from`, `text`).

## Still to do before going live

The `TODO(applink-docs)` markers are resolved from the published contracts. Left for the team:

| What | Why |
| --- | --- |
| Run each call once by hand with the real credentials (`node tools/applink.mjs curl <id>` in the Applink skill prints it) | Proves the credentials, provisioning and the server IP before any code is blamed |
| Honour `STOP`, `UNSUB`, `OFF` by calling Subscription Unregister (`/subscription/send`, `action "0"`) | Applink's rules for MO SMS; not built yet |
| Rate-limit OTP requests per number | Stops the OTP request being used to spam numbers |
| Store seen `requestId`s in the database | De-duplication is in memory today, so it resets on restart |
| One endpoint URL variable per provisioned service (`APPLINK_SMS_SEND_URL`, …) | Applink's recommendation; we use one `APPLINK_BASE_URL` |
| Delivery reports (`deliveryStatusRequest "1"` and a report callback) | Optional; not used yet |
| Applink's go-live checklist (`node tools/applink.mjs checklist`) | Before asking for production approval |

## Open questions for Applink

1. Is push USSD (`mt-init`) available for our app? Today the "kharap" follow-up menu goes by SMS because of this.
2. Can SMS carry Bangla Unicode, and at what encoding and per-part length? Today replies are Banglish (ASCII).
3. Does a subscription cover the subscriber's replies (MO SMS and USSD), or is each one billed?
4. Is a per-case CaaS charge with an OTP each time acceptable for a ৳10 review fee, or should doctor reviews be covered by the subscription instead? How do refunds work for a case a doctor could not review in time?
5. Rate limits per app for MT SMS, Flash SMS and USSD sessions.
6. Are numbers masked for our app? If so, how do we link a family member's number to a patient's (Kemon Achen needs both)? (2026-12-14: the portal shows number masking and advertisements switched on for our app and locked; we need both off.)
7. Which USSD code will we get, and can one code serve both patients and village doctors?
8. Server IP allow-listing for the demo and production servers (`E1303`).

## Deployment (documented, not attempted)

Applink only accepts calls from an allow-listed server IP, so the backend has to run on a server with a fixed public IP:

1. Run the backend behind HTTPS (for example uvicorn behind nginx or Caddy) on a VM with a static IP; give that IP to Applink.
2. Set `APPLINK_MODE=live`, `APPLINK_APP_ID`, `APPLINK_API_KEY` in `.env` on the server.
3. Register the webhook URLs (`/applink/sms/receive`, `/applink/ussd/receive`, `/applink/subscription/notify`, `/applink/caas/charging-notification`) in the Applink developer portal.
4. Use Postgres in production (`DATABASE_URL`), and add migrations before the first real data.
5. Work through "Still to do before going live" above first.
