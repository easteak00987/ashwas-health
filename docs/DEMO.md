# Demo walkthrough

Everything below works with no keys: mock Applink and the offline AI fallback. Start with `npm run dev` and open http://localhost:3000.

Demo phones (seeded):

| Phone | Who | Number |
| --- | --- | --- |
| Village doctor | Rafiq Mia, Kumarpur union | 01710000001 |
| Patient | Rahima Begum, 68 | 01710000002 |
| Family | Karim (son, Dhaka) | 01710000003 |

Demo MBBS doctors: Dr. Nusrat Jahan (BMDC A-00000-DEMO) and Dr. Tanvir Hasan (A-00001-DEMO). Both are labelled "Demo doctor".

## Using the simulator

Open **/try**. Pick a scenario, then press **Next step** (one at a time) or **Play all**. You can also type on any phone yourself. **Start over** clears everything (local SQLite only); **+1 day** moves the sandbox clock forward and sends any reminders that are due. On the patient's phone, type `*213#` to open the sandbox USSD menu.

## The seven scenarios

1. **GREEN.** `chele 3 bochor 14kg jor 2 din 101 kashi nai, dibo napa syp 7ml 3 bar`. The dose is right for 14 kg, so Ashwas confirms the plan in one SMS and offers Kemon Achen.
2. **AMBER, wrong antibiotic.** `meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa`. 48 breaths a minute is fast for a 3-year-old (pneumonia sign); the guideline's first-line antibiotic is amoxicillin, not azithromycin. The village doctor gets "Doctor dekhchen"; the case appears in **/doctor**; the doctor approves; the final reply with the corrected plan goes back. The ৳10 review fee then goes through Applink CaaS: an OTP arrives on the village doctor's phone and `PAY <OTP>` completes the charge.
3. **RED.** `chele 2 bochor khichuni, kichu khete parche na. baba 01710000003`. Convulsions and unable to drink are danger signs: an instant refer-now SMS with the nearest facility and "Ambulance 999", and the father is alerted at the same moment. Open `/r/<code>` with the code from the SMS to see the hospital's view.
4. **AMBER, same medicine twice.** `purush 35 jor 2 din dibo napa 500 + ace 500`. Napa and Ace are both paracetamol, so it goes to a doctor with "same medicine twice".
5. **New hypertension + Kemon Achen.** `mohila 68 matha ghora matha betha BP 170/100 dibo amlodipine 5mg` → AMBER (a new long-term medicine) → the doctor approves → the village doctor pays the review fee with `PAY <OTP>` → the village doctor sends `KA 01710000002 01710000003 Rahima` → Rahima gets an OTP and replies with it (consent) → Karim gets a welcome SMS → the village doctor confirms `DISP OK` → **+1 day**: Rahima gets a Flash SMS reminder and replies `3` (taken); once a day Ashwas then asks one question that fits her medicine (blood pressure: dizziness, chest pain, breathlessness, weak arm or slurred speech), and she replies `1` (fine) → she texts a home reading `BP 165/100` and `OSHUDH` for her medicine list → **+1 day**: she replies `2` (unwell), then `1` (matha ghora, dizzy) → Karim and the village doctor are alerted → the weekly summary goes to Karim. Open **/family** to see what Karim sees, and the **Kemon Achen** tab in **/doctor**.
6. **Bangla script.** `মেয়ে ৪ বছর ১৫ কেজি জ্বর ২ দিন ১০১ দিবো নাপা সিরাপ ৭ মিলি ৩ বার`. The same check works in Bangla script (GREEN).

**Doctor asks before deciding** (after scenario 2): in **/doctor**, open the case and type a question under *Conversation*, e.g. `Buke tana ache? Pani khete parche?`. It reaches Rafiq Mia's phone by SMS; he replies `<CODE> na, buke tana nai, pani khacche`. The answer pops up on the dashboard. Then choose *Write your own plan*, write `Amoxicillin syrup 250 mg TDS x 5 days. Stop Zimax.` and send: the AI words it in Banglish, and it cannot change a medicine or a number.

**The village doctor learns** (after scenario 2 is approved as drafted): Rafiq Mia also gets `Ashwas CODE shikkha: Shishur druto shash = pneumonia lokkhon...`. Then send `chele 2 bochor 12kg jor 2 din khashi nishshash 46 dibo amoxicillin syp 300mg 2 bar 5 din`: the antibiotic choice is right this time. The admin page shows *Antibiotic choice: 1 found, right in 1 later case since*.

7. **Outbreak warning.** Play it in a new private window, so fever cases from other scenarios do not count. Three fever cases from Kumarpur in a week are far above its usual level: every village doctor in Kumarpur gets "Ashwas shotorkota: ..." and the **Signals** tab in **/doctor** shows the counts and why it fired. With live AI each of these cases is also AMBER: the AI flags 3+ days of high fever for a doctor (it can only raise a verdict). The same check, run on Bangladesh's national monthly dengue counts 2013 to 2026 (OpenDengue, CC BY 4.0), flagged 6 of 7 epidemic years 1.7 months before the peak, with no alarm in the other 7 years: `uv run python scripts/backtest_signals.py <Bangladesh extract>`.

Patient SMS commands: `3` taken, `1` fine, `2` unwell, `BP 140/90`, `SUGAR 7.5`, `OXY 95`, `JOR 101`, `OSHUDH`, `MENU`, `STOP`. The USSD menu below works in the sandbox and goes live when Applink assigns our USSD code.

Also try: a USSD reading on Rahima's phone (`*213#` → `1` → `1` → `185/120`) shows a RED vitals alert to Karim and the village doctor; a case without weight for a child gets one clarifying question.

## Two-minute video script

| Time | Screen | Say |
| --- | --- | --- |
| 0:00 | Landing hero | "In rural Bangladesh most people first see a village doctor. Ashwas gives that doctor a second opinion by SMS, on any phone." |
| 0:15 | /phone, scenario 2, Next step | "The village doctor texts the case and the medicine they plan to give, in Banglish." |
| 0:30 | /doctor, the AMBER case | "Rules, not the AI, decide: fast breathing means pneumonia, and the guideline says amoxicillin. A real MBBS doctor approves." |
| 0:50 | /phone, the final reply | "The corrected plan is back on the village doctor's phone in minutes." |
| 1:00 | /phone, scenario 3 | "Danger signs skip the queue: refer now, nearest hospital, and the family is told at the same moment." |
| 1:15 | /phone, scenario 5 (Play all) | "For long-term medicines, Kemon Achen reminds the patient by Flash SMS. When Rahima feels dizzy, her son in Dhaka hears at once." |
| 1:35 | /family | "This is what her son sees." |
| 1:45 | Landing, Applink section | "SMS, Flash SMS, USSD, OTP, subscriptions and charging, all on Applink with Banglalink. Doctor er ashwas, poribarer ashwas." |

## Live AI (optional)

Put `ANTHROPIC_API_KEY=` (or `OPENAI_API_KEY` / `GEMINI_API_KEY` with `LLM_PROVIDER`) in `.env` and restart. The header badge changes from "AI: fallback" to "AI: live". Verdicts do not change: they come from the rules either way.
