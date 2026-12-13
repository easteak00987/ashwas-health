"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { DemoNotice } from "@/components/DemoNotice";
import { VerdictBadge } from "@/components/VerdictBadge";
import { api, type CaseDetail } from "@/lib/api";
import { patientLine, pretty } from "@/lib/format";

type Referral = Pick<CaseDetail, "code" | "verdict" | "status" | "patient" | "symptoms" | "danger_signs" | "ai_summary" | "village_doctor" | "union" | "facility" | "created_at" | "rule_hits">;

// Read-only page a receiving hospital opens with the referral code from the SMS.
export default function ReferralPage() {
  const { code } = useParams<{ code: string }>();
  const [r, setR] = useState<Referral | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Referral>(`/r/${encodeURIComponent(code)}`).then(setR, () => setError("This referral link is not valid or has expired. Ask the village doctor to send the case again."));
  }, [code]);

  return (
    <>
      <main className="mx-auto w-full max-w-2xl flex-1 px-5 py-10">
        <p className="font-display text-lg font-bold">Ashwas <span className="font-normal text-muted">referral</span></p>
        {error ? (
          <p role="alert" className="mt-8 text-lg">{error}</p>
        ) : !r ? (
          <div className="mt-8 h-48 animate-pulse rounded-[16px] bg-white/60" aria-label="Loading" />
        ) : (
          <article className="mt-6 rounded-[16px] border border-line bg-white p-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="font-mono text-sm text-muted">Ref {r.code} · {r.created_at.replace("T", " ").slice(0, 16)}</p>
                <h1 className="mt-1 font-display text-3xl font-semibold">{patientLine(r.patient)}</h1>
              </div>
              {r.verdict && <VerdictBadge verdict={r.verdict} />}
            </div>
            {!!r.danger_signs.length && <p className="mt-4"><strong>Danger signs:</strong> {r.danger_signs.map(pretty).join(", ")}</p>}
            {!!r.symptoms.length && <p className="mt-1"><strong>Symptoms:</strong> {r.symptoms.map(pretty).join(", ")}</p>}
            <p className="mt-4 whitespace-pre-line text-[15px] leading-relaxed">{r.ai_summary}</p>
            <ul className="mt-4 grid gap-1 text-sm">
              {r.rule_hits.map((h) => <li key={h.id}>{h.description} <span className="text-muted">({h.source})</span></li>)}
            </ul>
            <p className="mt-4 border-t border-line pt-4 text-sm">
              Sent by {r.village_doctor} (village doctor, {r.union}){r.facility ? <> to <strong>{r.facility.name}</strong></> : null}.
            </p>
          </article>
        )}
      </main>
      <DemoNotice />
    </>
  );
}
