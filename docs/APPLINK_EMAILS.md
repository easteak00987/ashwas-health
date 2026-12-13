# Applink approval emails (drafts)

Two emails for AppQuest 2.0: one to approve the team's service-provider (SP) account, one to approve the Ashwas application. Replace every `[…]` before sending. Team members' contact details are kept out of this public repo: the team keeps a filled-in copy locally. Send from the address registered on the SP account. Never put the API key or a password in an email.

Fill in once:

| Placeholder | What to put |
| --- | --- |
| `[Recipient address]` | The approval address AppQuest 2.0 / Applink gave the teams |
| `[SP username]` | The username you registered at dev.applink.com.bd |
| `[Application ID]` | `APP_…` from the portal, if already shown |
| `[Organisation / university]` | As entered on the SP profile |
| `[Contact name]`, `[Contact phone]` | The team lead's name and phone number |
| `[Server IP]` | Output of `curl -4 https://api.ipify.org` on the server (see `docs/GO_LIVE.md`) |
| `[Domain]` | The HTTPS domain the server uses |
| `[Test numbers]` | The team's Banglalink test numbers to whitelist |

---

## 1. SP account approval

**To:** [Recipient address]
**Subject:** AppQuest 2.0 | SP account approval | FOUR04

Dear Applink team,

We are team **FOUR04**, taking part in **AppQuest 2.0** in the **Intra University** track. We have registered a service-provider account on the Applink developer portal and would like to request its approval.

- Team name: FOUR04 (4 members)
- Track: Intra University
- SP username: [SP username]
- Organisation / university: [Organisation / university]
- Project title: **Ashwas**
- Application name: Ashwas
- Contact: [Contact name], [Contact phone]

Ashwas ("reassurance") gives rural village doctors a guideline check by SMS on any phone, sends medicine reminders and check-ins to patients, and keeps their families informed. It is built on Applink's SMS, USSD, Subscription, OTP and CaaS APIs.

Please let us know if any further information or documents are needed.

Kind regards,
[Contact name]
Team FOUR04, AppQuest 2.0

---

## 2. App approval

**To:** [Recipient address]
**Subject:** AppQuest 2.0 | App approval | FOUR04

Dear Applink team,

Team **FOUR04** (AppQuest 2.0, **Intra University** track) requests approval of our application **Ashwas** for the project **Ashwas**. We would like to start in Limited Production with our test numbers.

- Team name: FOUR04
- Track: Intra University
- SP username: [SP username]
- Application name: Ashwas
- Application ID: [Application ID]
- Project title: **Ashwas**

**What the application does.** A village doctor texts a patient's case and planned treatment; Ashwas checks it against guideline rules and replies (GREEN), routes it to an MBBS doctor for review (AMBER), or sends an immediate referral (RED). With the patient's OTP consent, Ashwas sends medicine reminders and check-ins and alerts the family if the patient is unwell or misses doses.

**APIs requested**

| API | Use |
| --- | --- |
| SMS (MT, incl. Flash SMS) and MO SMS | Case messages and replies; Flash SMS medicine reminders |
| USSD | Patient menu: BP / sugar readings, "my medicines", daily check-in (ASCII) |
| Subscription | Village doctor subscription (about BDT 50 per month); family subscription for a parent |
| OTP | The patient's consent before reminders start (not used as a login) |
| CaaS | BDT 10 one-time charge to the village doctor for each case an MBBS doctor reviews, confirmed by the doctor with the CaaS OTP |

**Charging disclosure.** The BDT 10 review fee is stated in the SMS that asks the village doctor for the CaaS OTP, and no review fee is charged without that OTP. [Describe how the subscription price and frequency are shown to users before they subscribe.]

**Technical details**

- Server IP to allow-list: [Server IP]
- MO SMS URL: `https://[Domain]/api/applink/sms/receive`
- USSD receive URL: `https://[Domain]/api/applink/ussd/receive`
- Subscription notification URL: `https://[Domain]/api/applink/subscription/notify`
- CaaS charging notification URL: `https://[Domain]/api/applink/caas/charging-notification`
- Requested SMS keyword: [Keyword, e.g. ASHWAS]
- Numbers to whitelist for Limited Production: [Test numbers]

**Questions.** Could you also confirm: (1) whether push USSD (`mt-init`) can be provisioned for our app; (2) whether SMS can carry Bangla Unicode text; (3) which USSD code we will be assigned.

Kind regards,
[Contact name]
Team FOUR04, AppQuest 2.0
[Contact phone]
