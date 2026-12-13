"use client";

import { Phone, Printer } from "lucide-react";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { VerdictBadge } from "@/components/VerdictBadge";
import { CardSkeleton, CopyButton, Loading, Tel } from "@/components/ui";
import { api, type CaseDetail } from "@/lib/api";
import { patientLine, pretty } from "@/lib/format";

type Referral = Pick<CaseDetail, "code" | "verdict" | "status" | "patient" | "symptoms" | "danger_signs" | "ai_summary" | "village_doctor" | "union" | "created_at" | "rule_hits"> & {
  facility: { name: string; type: string; phone?: string } | null;
};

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
      <main id="main" className="mx-auto w-full max-w-2xl flex-1 px-5 py-10">
        <div className="flex flex-wrap items-center gap-3">
          <p className="font-display text-lg font-bold">Ashwas <span className="font-normal text-muted">referral</span></p>
          {r && (
            <button onClick={() => window.print()} className="no-print ml-auto inline-flex min-h-11 items-center gap-1.5 whitespace-nowrap rounded-[10px] border border-line px-3 text-sm">
              <Printer className="size-4" aria-hidden /> Print
            </button>
          )}
        </div>
        <a href="tel:999" className="no-print mt-5 flex min-h-14 items-center justify-center gap-2 whitespace-nowrap rounded-[14px] bg-verdict-red-strong px-5 text-lg font-semibold text-white shadow-[0_6px_18px_-6px_color-mix(in_srgb,var(--color-verdict-red)_70%,black)]">
          <Phone className="size-5" aria-hidden /> Emergency? Call 999
        </a>
        {error ? (
          <p role="alert" className="mt-8 text-lg">{error}</p>
        ) : !r ? (
          <Loading label="Loading referral"><CardSkeleton lines={5} className="mt-6 p-6" /></Loading>
        ) : (
          <article className="print-sheet mt-6 rounded-[16px] border border-line bg-white p-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="flex flex-wrap items-center gap-x-1 font-mono text-sm text-muted">Ref {r.code} <CopyButton value={r.code} label={`Copy referral code ${r.code}`} /> · {r.created_at.replace("T", " ").slice(0, 16)}</p>
                <h1 className="mt-1 font-display text-[32px] font-semibold">{patientLine(r.patient)}</h1>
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
              Sent by {r.village_doctor} (village doctor, {r.union}){r.facility ? <> to <strong>{r.facility.name}</strong>{r.facility.phone && <> (<Tel phone={r.facility.phone} />)</>}</> : null}.
            </p>
          </article>
        )}
      </main>
    </>
  );
}
