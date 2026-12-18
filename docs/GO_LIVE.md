# Going live on Applink

How to move Ashwas from the built-in mock to the real Applink platform. The code is the same in every stage; only `.env` and the Applink portal settings change.

> **Read first.**
> - Applink has **no separate sandbox**. The first approval stage, **Limited Production**, is the test environment: real credentials, real SMS, but only phone numbers on the app's whitelist can use it. A number that is not whitelisted gets `E1343` and, from the phone, nothing seems to happen.
> - Ashwas is a hackathon MVP. The doctor dashboard has **no real login** (it is a demo doctor picker), and every clinical rule is a demo placeholder. Use Limited Production with the team's own test phones only, and **no real patients**, until real authentication is added and a doctor has verified the rules.
> - Never commit `.env`. The API key can charge real subscribers real money.

## 0. What you need

| Item | Where it comes from |
| --- | --- |
| Applink service-provider (SP) account | https://user.applink.com.bd ("Register as a New User"; the same site is where you log in), then the SP account approval email (see `docs/APPLINK_EMAILS.md`) |
| An Applink application with SMS, USSD, Subscription, OTP and CaaS enabled | Created in the portal, then the app approval email |
| `applicationId` (`APP_…`) and the API key | Shown on the app / emailed to the SP account's address on approval |
| A server with a **static public IP** and **HTTPS** | Any VM. Serverless hosts with changing IPs will fail with `E1303` |
| A domain name pointing at the server, with a TLS certificate | e.g. Caddy or nginx + Let's Encrypt |
| Two or three **Banglalink** SIMs for testing | The team's own phones: village doctor, patient, family. Applink runs on Banglalink only (numbers starting 019 or 014) |

## 1. Run Ashwas on the server

```bash
git clone https://github.com/easteak00987/ashwas-health.git && cd ashwas-health
npm install && npm run setup
npm run build                       # web production build
```

Run the backend and the web app as services (systemd, pm2 or Docker):

```bash
cd backend && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
cd web && npx next start -p 3000    # BACKEND_URL=http://127.0.0.1:8000
```

Put a reverse proxy with HTTPS in front of port 3000. The web app forwards every `/api/*` request to the backend, so the backend itself never needs to be public.

## 2. Find the server's public IP

Run this **on the server** (not on a laptop):

```bash
curl -4 https://api.ipify.org
```

Add that IP to the application's **allowed host addresses** in the Applink portal. Calls from any other IP fail with `E1303`.

## 3. Set `.env` on the server

```ini
APPLINK_MODE=live
APPLINK_BASE_URL=https://api.applink.com.bd
APPLINK_APP_ID=<the applicationId from the dashboard>
APPLINK_API_KEY=<the key from the email>   # never commit it
APPLINK_SMS_KEYWORD=ASHWAS         # the keyword set in the portal; stripped from incoming SMS
APPLINK_USSD_PUSH_ENABLED=false     # true only if Applink confirms push USSD (mt-init) is provisioned

DEMO_TIME_ACCELERATION=false        # turns off the demo "+1 day" clock
DATABASE_URL=sqlite:///./ashwas.db  # fine for Limited Production; use Postgres for Production
BACKEND_URL=http://127.0.0.1:8000

OPENAI_API_KEY=                     # optional; empty = offline fallback AI
```

Until both values are real, the backend refuses to start in live mode (it says which value is missing) instead of sending placeholders to Applink; keep `APPLINK_MODE=mock` until the app is approved. In live mode the backend also refuses the demo reset (`POST /demo/reset`) and refuses to start, rather than wipe the data, if the database schema is out of date.

## 4. Set the webhook URLs in the Applink portal

Use your HTTPS domain; `https://ashwas.example.com` below is a placeholder.

| Portal setting | URL |
| --- | --- |
| SMS: MO / receive URL | `https://ashwas.example.com/api/applink/sms/receive` |
| USSD: receive URL | `https://ashwas.example.com/api/applink/ussd/receive` |
| Subscription: notification URL | `https://ashwas.example.com/api/applink/subscription/notify` |
| CaaS: charging notification URL | `https://ashwas.example.com/api/applink/caas/charging-notification` |

If the portal offers only one notification URL, `https://ashwas.example.com/api/applink/notify` accepts both subscription and charging notifications. Also set the SMS **shortcode and keyword** that route village doctors' messages to Ashwas, and ask Applink for the USSD code (the simulator's `*213#` is a placeholder).

Restart the backend after changing `.env`. The dashboard header should show `Applink: live`.

## 5. Whitelist the test phones

In Limited Production, add the team's test numbers to the app's whitelist in the portal. Register one as the village doctor by texting `REG <name> <union> <upazila>` to the shortcode (with the keyword).

## 6. First tests with a real Banglalink phone

Do them in this order; each one proves the step before it. Watch the dashboard's **Audit log** tab: every Applink call is logged with its `statusCode` (never the key, OTPs or reference numbers).

1. **Credentials, IP and provisioning, before any phone:** from the server, run the Base Size call by hand (`node tools/applink.mjs curl subscription-query-base` in hSenid's Applink skill prints it). `S1000` means credentials, allow-listing and provisioning are right. `E1303` = IP not allow-listed; `E1313` = wrong app ID or key; `E1309` = that API is not provisioned.
2. **MO SMS in, SMS out:** from the village doctor phone, send `<keyword> chele 3 bochor 14kg jor 2 din 101 kashi nai, dibo napa syp 7ml 3 bar`. Expect a GREEN reply within a minute. Nothing in the audit log = the MO URL or keyword is wrong; an `sms_in` with no reply = check the outgoing `/sms/send` status code.
3. **AMBER and the review fee (CaaS, real money: ৳10):** send scenario 2's text, approve it in `/doctor`, then on the phone: the final reply, an OTP from Applink, and the request to reply `PAY <OTP>`. Reply with it. The fee shows paid only after the **charging notification** arrives; if it never does, check the CaaS notification URL.
4. **RED:** scenario 3's text should return the refer-now message at once.
5. **Kemon Achen consent (OTP):** after an approved case, `KA <patient phone> <family phone> Rahima`; the patient phone gets Applink's OTP and replies with it; the family phone gets the welcome SMS; then `DISP OK`.
6. **Flash SMS reminder:** wait for the next dose time (09:00 for a once-a-day medicine like amlodipine); the patient phone should show a Flash SMS. Reply `3`.
7. **USSD:** dial the app's USSD code on the patient phone, choose `1` then `1`, enter `150/90`. Screens must be plain ASCII.
8. **Opt-out:** text `STOP` from a test phone. **Not built yet**: Applink requires it before Production (see "Still to do before going live" in `docs/APPLINK.md`).

## 7. Before asking for Production

- Finish "Still to do before going live" in `docs/APPLINK.md` (STOP / UNSUB handling, OTP rate limiting, persistent callback de-duplication).
- Add real doctor authentication and replace the demo doctors.
- Have a qualified doctor verify every rule and dose; verify the drug list against the DGDA register.
- Move to Postgres with migrations.
- Run Applink's go-live checklist: `node tools/applink.mjs checklist` in the Applink skill.

## Going back to the mock

Set `APPLINK_MODE=mock` (and `DEMO_TIME_ACCELERATION=true`) and restart. The Try it page at `/try` works again.
