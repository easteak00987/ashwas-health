# Applink integration

Ashwas uses Applink (hSenid, with Banglalink) for every contact with phones. All of it goes through one interface, `ApplinkClient` in `backend/app/applink/client.py`, with two implementations:

- **Mock (`APPLINK_MODE=mock`, default):** outgoing messages go to the `outbox` table. The phone simulator (`/phone`) reads it and posts incoming SMS and USSD to the same webhook routes Applink would call. OTP codes are shown in the simulator. Subscriptions and charges are recorded in the database and the audit log; no money moves.
- **Live (`APPLINK_MODE=live`):** HTTP calls to `APPLINK_BASE_URL` (`https://api.applink.com.bd`) with `APPLINK_APP_ID` and `APPLINK_PASSWORD`. This is a **skeleton**: paths and field names are marked `TODO(applink-docs)` and must be checked against the official documentation at https://dev.applink.com.bd before use.

## APIs we use

| Applink API | Ashwas uses it for | Who pays | Client method |
| --- | --- | --- | --- |
| SMS (MT, encoding 0) | Verdicts, clarifying questions, referrals, family alerts, weekly summaries | Subscriber, ৳2 per SMS | `send_sms(to, text)` |
| Flash SMS (encoding 240) | Kemon Achen medicine reminders | Subscriber | `send_sms(to, text, flash=True)` |
| SMS (MO) | Village doctor cases, `REG`, `KA`, `DISP`; patient replies `1/2/3`; family `SUMMARY` | | webhook `POST /applink/sms/receive` |
| USSD | Patient menu: readings (BP / sugar), "Amar oshudh", check-in. ASCII only; each menu billed ৳2 to the subscriber | Subscriber | `ussd_send(session, to, text, op)`, webhook `POST /applink/ussd/receive` |
| OTP | The patient's consent before Kemon Achen starts. **Consent only, never login** | | `request_otp(to)`, `verify_otp(ref, code)` |
| Subscription | Village doctors (about ৳50 / month); a family's Kemon Achen subscription for a parent | Subscriber | `subscription_status(to)` |
| CaaS (charging) | ৳10 for each case an MBBS doctor reviews | Village doctor | `caas_charge(to, amount)` |
| Notifications | Subscription and charging callbacks (logged for now) | | webhook `POST /applink/notify` |

Known facts used by the code: success status `S1000`; SMS encodings 0 (text), 240 (Flash), 245 (binary); USSD text must be ASCII (romanised Bangla); subscriber numbers may arrive masked; the server IP must be allow-listed (error `E1303`).

## Mock vs live

| | Mock | Live |
| --- | --- | --- |
| Outgoing SMS / USSD | `outbox` table, shown in `/phone` | HTTP to Applink |
| Incoming | `/phone` posts to the webhooks | Applink posts to the webhooks |
| OTP | Code generated locally, shown in `/phone` | Applink sends the code |
| Subscription | `subscriptions` table, auto-active | Applink subscription status |
| CaaS | Audit log entry only | Real charge |
| Push USSD (`mt-init`) | Refused unless `APPLINK_USSD_PUSH_ENABLED=true` | Only if provisioned |

The webhooks accept both the field names we expect from Applink (`sourceAddress`, `message`, `sessionId`; `tel:880…` numbers are converted to `01…`) and the simulator's (`from`, `text`).

## TODO(applink-docs): check against the official schema

| Where | What to check |
| --- | --- |
| `client.py` `_post` | Auth: are `applicationId` and `password` sent in the body? Response shape (`statusCode`, `statusDetail`) |
| `client.py` `send_sms` | Path (`/sms/send`?), `destinationAddresses` format (`tel:880…`), `message`, `encoding` (0 / 240), `sourceAddress` |
| `client.py` `ussd_send` | Path (`/ussd/send`?), `sessionId`, `ussdOperation` values (`mt-cont`, `mt-fin`, `mt-init`), `destinationAddress` |
| `client.py` `request_otp` / `verify_otp` | Paths, `subscriberId`, `referenceNo`, `otp`, and the app metadata the OTP request needs |
| `client.py` `subscription_status` | Path and response values (`REGISTERED` / `UNREGISTERED`?) |
| `client.py` `caas_charge` | Path (`/caas/direct/debit`?), `externalTrxId`, `amount` format, `paymentInstrumentName` |
| `api.py` `/applink/sms/receive` | Incoming field names (`sourceAddress`, `message`, `requestId`, `encoding`), the expected acknowledgement |
| `api.py` `/applink/ussd/receive` | Incoming field names (`sessionId`, `ussdOperation` `mo-init` / `mo-cont`, `message`), whether the reply goes in the HTTP response or through `ussd_send` |
| `api.py` `/applink/notify` | Payloads for subscription and charging notifications |

## Open questions for Applink

1. Is push USSD (`mt-init`) available for our app? Today the "kharap" follow-up menu goes by SMS because of this.
2. Can SMS carry Bangla Unicode, and at what encoding and per-part length? Today replies are Banglish (ASCII).
3. Does a subscription cover the subscriber's replies (MO SMS and USSD), or is each one billed?
4. How do refunds work for a CaaS charge on a case that a doctor could not review in time?
5. Rate limits per app for MT SMS, Flash SMS and USSD sessions.
6. Are numbers masked for our app? If so, how do we link a family member's number to a patient's (Kemon Achen needs both)?
7. Which USSD code will we get, and can one code serve both patients and village doctors?
8. Server IP allow-listing for the demo and production servers (`E1303`).

## Deployment (documented, not attempted)

Applink only accepts calls from an allow-listed server IP, so the backend has to run on a server with a fixed public IP:

1. Run the backend behind HTTPS (for example uvicorn behind nginx or Caddy) on a VM with a static IP; give that IP to Applink.
2. Set `APPLINK_MODE=live`, `APPLINK_APP_ID`, `APPLINK_PASSWORD` in `.env` on the server.
3. Register the webhook URLs (`/applink/sms/receive`, `/applink/ussd/receive`, `/applink/notify`) in the Applink developer portal.
4. Use Postgres in production (`DATABASE_URL`), and add migrations before the first real data.
5. Resolve every `TODO(applink-docs)` above first.
