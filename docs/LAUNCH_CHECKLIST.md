# Launch checklist: what people (not code) must do before real patients use Ashwas

Each item names who should do it. Nothing here can be faked in code.

## Accounts and access
- [ ] **Create the first admin** on the production server: `uv run python -m app.admin create-admin --phone 01XXXXXXXXX --name "..."`. Owner: team lead.
- [ ] **Verify every doctor's BMDC number** on the BMDC register before approving them in /admin. Owner: admin. (Ashwas does not scrape or call the BMDC site.)

## Applink
- [ ] **Get the Applink egress IP list** from support@applink.com.bd and set `APPLINK_ALLOWED_IPS`. Applink signs nothing; without the allow-list, the charging-notification webhook is guarded only by our random transaction ids. Owner: team lead.
- [ ] **Confirm sign-in SMS**: login codes go out as ordinary SMS through Applink (not the Applink OTP API, which is for subscription consent). Confirm with Applink that this use is allowed and how it is billed. Owner: team lead.
