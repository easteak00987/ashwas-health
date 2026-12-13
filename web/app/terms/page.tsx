import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage } from "@/components/LegalPage";

export const metadata: Metadata = { title: "Terms", description: "The terms for using Ashwas: decision support for village doctors, MBBS review, and Kemon Achen for families." };

export default function TermsPage() {
  return (
    <LegalPage title="Terms" updated="13 December 2026">
      <h2>What Ashwas is</h2>
      <p>
        Ashwas is decision support. It checks a treatment plan a village doctor sends against a set of guideline rules and, where the rules say so, asks a
        registered MBBS doctor to review it. It does not examine patients and does not replace a doctor.
      </p>

      <h2>Who is responsible</h2>
      <ul>
        <li>The <strong>reviewing MBBS doctor</strong> is responsible for every prescription they approve or edit.</li>
        <li>The <strong>village doctor</strong> remains responsible for the patient in front of them, including referring to hospital when a danger sign is present, whatever Ashwas replies.</li>
        <li>In an emergency, call <strong>999</strong> or go to the nearest hospital. Do not wait for an SMS.</li>
      </ul>

      <h2>Doctor accounts</h2>
      <p>
        MBBS doctors sign up with their BMDC registration number. An administrator checks it before the account can review cases. Doctors must keep their
        phone secure, must not share sign-in codes, and must review each case on its own merits.
      </p>

      <h2>Kemon Achen</h2>
      <p>
        Kemon Achen starts only after the patient agrees by replying to a code on their own phone. It sends reminders and tells the family when doses are
        missed or the patient feels unwell. It is not a monitoring or emergency service. Reply STOP at any time to end it.
      </p>

      <h2>Charges</h2>
      <p>SMS and USSD are charged by the mobile operator through Applink. Subscription and review fees are shown and confirmed on the phone before any charge.</p>

      <h2>Questions</h2>
      <p>See the <Link href="/privacy">privacy page</Link> for how data is handled, or <Link href="/contact">contact us</Link>.</p>
    </LegalPage>
  );
}
