import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage } from "@/components/LegalPage";

export const metadata: Metadata = {
  title: "Privacy",
  description: "What Ashwas collects by SMS and USSD, why, who sees it, the AI provider, how long it is kept, and how to stop and delete.",
};

export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy" updated="13 December 2026">
      <p>
        Ashwas handles health information. This page says, in plain words, what we collect, why, who can see it and how to make it stop.
        It describes how the service actually works today.
      </p>

      <h2>What we collect</h2>
      <ul>
        <li><strong>From village doctors, by SMS:</strong> their mobile number, name and union when they register, and the case messages they send: a patient&apos;s age, sex, weight, symptoms, readings and the medicines they plan to give. Village doctors are asked not to put patient names in case messages.</li>
        <li><strong>For Kemon Achen, with the patient&apos;s consent:</strong> the patient&apos;s mobile number and name, one family member&apos;s mobile number, the approved medicines, whether each reminder was answered, check-in replies (&ldquo;bhalo&rdquo;, &ldquo;kharap&rdquo;, symptoms) and blood pressure or sugar readings entered by SMS or USSD. Consent is given by replying to a one-time code sent to the patient&apos;s phone.</li>
        <li><strong>From MBBS doctors and family members who sign in:</strong> their mobile number, and for doctors their name and BMDC registration number.</li>
        <li><strong>An audit log</strong> of every message in and out, every rule that fired, every AI call and every doctor action, so that each decision can be traced.</li>
      </ul>

      <h2>Why</h2>
      <p>
        To check a village doctor&apos;s treatment plan against the guideline, to have an MBBS doctor review the cases that need one, to send danger-sign
        referrals at once, and, for patients on Kemon Achen, to send medicine reminders and tell the family when something is wrong. We do not sell data
        and do not use it for advertising.
      </p>

      <h2>Who sees it</h2>
      <ul>
        <li><strong>MBBS doctors</strong> approved by Ashwas see the cases in the review queue. Every action they take is recorded with their name and BMDC number.</li>
        <li><strong>The village doctor</strong> who sent a case gets the replies about it.</li>
        <li><strong>The family contact</strong> sees only the relative whose Kemon Achen enrolment lists their number: doses, check-ins, readings and the weekly summary.</li>
        <li><strong>The receiving hospital</strong>, for a danger-sign referral, can open a read-only summary for 72 hours through a link that cannot be guessed. It shows no phone numbers.</li>
        <li><strong>Applink and Banglalink</strong> carry the SMS and USSD messages, as for any text message.</li>
        <li><strong>Ashwas administrators</strong> can read the audit log to check the service is working correctly.</li>
      </ul>

      <h2>The AI provider</h2>
      <p>
        When an AI provider is switched on, Ashwas sends it the text of a case message to read it into a structured form, and short facts to word
        replies and summaries. Phone numbers are removed from everything before it is sent, and names are never sent. The AI does not decide anything
        medical: fixed rules decide urgency and doses, and a doctor approves every case that needs one. Without an AI provider, Ashwas reads messages with
        its own rules and nothing leaves our servers except the SMS itself.
      </p>

      <h2>How long we keep it</h2>
      <ul>
        <li>Sign-in codes: 5 minutes. Sign-in sessions: 12 hours.</li>
        <li>Hospital referral links: 72 hours.</li>
        <li>Case records, Kemon Achen records and the audit log: kept while they are needed for the patient&apos;s care and to show how each decision was made, and deleted on request as described below.</li>
      </ul>

      <h2>How to stop, and how to delete</h2>
      <ul>
        <li><strong>Stop Kemon Achen:</strong> the patient or the family contact replies <span className="code">STOP</span> to any Kemon Achen SMS. Reminders, alerts and summaries stop at once.</li>
        <li><strong>Delete your records:</strong> ask the village doctor or <Link href="/contact">contact us</Link>. We check that the request comes from you and then delete the records linked to your number.</li>
        <li><strong>Doctor accounts:</strong> contact us to close your account.</li>
      </ul>

      <h2>Security</h2>
      <p>
        The dashboard and family view need a sign-in code sent to your phone. Every page that shows patient information checks who is asking. Data is sent
        over HTTPS, and access is recorded in the audit log.
      </p>
    </LegalPage>
  );
}
