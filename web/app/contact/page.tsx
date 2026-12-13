import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalPage";

export const metadata: Metadata = { title: "Contact", description: "How to reach the Ashwas team." };

const EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "";

export default function ContactPage() {
  return (
    <LegalPage title="Contact" updated="13 December 2026">
      <p><strong>In an emergency, call 999.</strong> Ashwas cannot send help.</p>
      <h2>Patients and families</h2>
      <p>Talk to your village doctor first. To stop Kemon Achen, reply STOP to any Kemon Achen SMS.</p>
      <h2>Doctors, partners and privacy requests</h2>
      {EMAIL ? (
        <p>
          Email <a href={`mailto:${EMAIL}`} className="code">{EMAIL}</a>. For a privacy or deletion request, write from or mention the mobile number the
          records are linked to, so we can find them and check the request is yours.
        </p>
      ) : (
        <p>Ask the village doctor who enrolled you to pass your request to the Ashwas team.</p>
      )}
    </LegalPage>
  );
}
