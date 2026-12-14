"use client";

import { useCallback, useEffect, useState } from "react";
import { AIStatus } from "@/components/Decision";
import { AppHeader } from "@/components/AppHeader";
import { useMe } from "@/components/SignIn";
import { BUTTON, CardSkeleton, ConfirmButton, Loading } from "@/components/ui";
import { useRouter } from "next/navigation";
import { api, post, type AuditRow, type KaPatientRow, type Me } from "@/lib/api";

type DoctorRow = Me & { created_at: string; reviews: number; questions: number; paid_reviews: number; earned_bdt: number };
type VillageDoctorRow = { id: number; code: string; name: string; phone: string; union: string; upazila: string; subscription: string; cases: Record<string, number>; last_case: string | null;
  learning: { topic: string; title: string; mistakes: number; right_since_last: number; repeated_after_lesson: number }[] };
const STATUS: Record<Me["status"], string> = { pending: "Waiting", approved: "Approved", rejected: "Rejected", closed: "Closed" };

export default function AdminPage() {
  const { me, signOut } = useMe(); // the layout has already checked this is an admin, on the server
  const [doctors, setDoctors] = useState<DoctorRow[] | null>(null);
  const [audit, setAudit] = useState<AuditRow[] | null>(null);
  const [patients, setPatients] = useState<KaPatientRow[] | null>(null);
  const [villageDoctors, setVillageDoctors] = useState<VillageDoctorRow[] | null>(null);
  const [error, setError] = useState("");
  const isAdmin = me?.role === "admin";
  const router = useRouter();

  const load = useCallback(() => {
    api<DoctorRow[]>("/admin/doctors").then(setDoctors, (e) => setError(String(e)));
    api<AuditRow[]>("/audit?limit=200").then(setAudit, (e) => setError(String(e)));
    api<KaPatientRow[]>("/kemon/patients").then(setPatients, (e) => setError(String(e)));
    api<VillageDoctorRow[]>("/admin/village-doctors").then(setVillageDoctors, (e) => setError(String(e)));
  }, []);

  useEffect(() => {
    if (isAdmin) load();
  }, [isAdmin, load]);

  async function run(path: string, body?: unknown) {
    try {
      const result = await post<{ sms_accepted?: boolean }>(path, body);
      setError(result?.sms_accepted === false ? "Decision saved. SMS notification was not confirmed." : "");
      load();
    } catch (e) {
      setError(String(e).replace(/^Error: \d+: /, ""));
    }
  }
  const decide = (id: number, approve: boolean) => run(`/admin/doctors/${id}`, { approve });

  const th = "px-3 py-2 font-medium";
  return (
    <>
      <AppHeader />
      <main id="main" className="mx-auto w-full max-w-[1240px] flex-1 px-5 py-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="font-display text-2xl font-bold tracking-tight">Ashwas admin</h1>
          <AIStatus /> <a className="underline" href="/admin/ai">AI activity</a>
          <button onClick={() => signOut().then(() => router.refresh())} className="-mr-3 ml-auto min-h-11 whitespace-nowrap rounded-[10px] px-3 text-sm text-muted hover:text-ink">Sign out</button>
        </div>
        {error && <p role="alert" className="mt-3 text-sm text-verdict-red-strong">{error}</p>}

        <section aria-labelledby="doc-h" className="mt-6">
          <h2 id="doc-h" className="font-display text-lg font-semibold">Doctors</h2>
          <p className="mt-1 text-sm text-muted">Check each BMDC number on the BMDC register before approving. Approved doctors can review and approve AMBER cases. Owed: Tk 7 of each Tk 10 review fee the village doctor paid, paid out by the team each month.</p>
          <div tabIndex={0} className="mt-3 relative overflow-x-auto rounded-[16px] border border-line bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line text-[13px] uppercase tracking-wide text-muted">
                <tr><th className={th}>Name</th><th className={th}>BMDC</th><th className={th}>Mobile</th><th className={th}>Status</th><th className={`${th} text-right`}>Reviews</th><th className={`${th} text-right`}>Owed</th><th className={th}><span className="sr-only">Actions</span></th></tr>
              </thead>
              <tbody>
                {(doctors ?? []).map((d) => (
                  <tr key={d.id} className="border-b border-line/60 last:border-0">
                    <td className="px-3 py-2.5 font-medium">{d.name}</td>
                    <td className="code px-3 py-2.5 text-[13px]">{d.bmdc}</td>
                    <td className="code px-3 py-2.5 text-[13px]">{d.phone}</td>
                    <td className="px-3 py-2.5">{STATUS[d.status]}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums" title={`${d.questions} questions asked`}>{d.reviews}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums" title={`${d.paid_reviews} paid reviews`}>Tk {d.earned_bdt}</td>
                    <td className="px-3 py-2.5">
                      <span className="flex flex-wrap justify-end gap-2">
                        {d.status === "closed" ? <span className="text-sm text-muted">Closed by the doctor</span> : <>
                          {d.status !== "approved" && <button onClick={() => decide(d.id, true)} className={BUTTON.primary}>Approve {d.name.split(" ")[0]}</button>}
                          {d.status !== "rejected" && <ConfirmButton label="Reject" question={`Reject ${d.name}? We will try to notify them by SMS. They cannot sign in.`} confirmLabel="Yes, reject" onConfirm={() => decide(d.id, false)} />}
                        </>}
                      </span>
                    </td>
                  </tr>
                ))}
                {doctors && !doctors.length && <tr><td colSpan={7} className="px-3 py-8 text-center text-muted">No doctor accounts yet. Doctors ask for one from the Ashwas Doctor sign-in page.</td></tr>}
                {!doctors && <tr><td colSpan={7} className="p-3"><Loading label="Loading doctors"><CardSkeleton lines={1} /><CardSkeleton lines={1} /></Loading></td></tr>}
              </tbody>
            </table>
          </div>
        </section>

        <section aria-labelledby="vd-h" className="mt-8">
          <h2 id="vd-h" className="font-display text-lg font-semibold">Village doctors</h2>
          <p className="mt-1 text-sm text-muted">They join by SMS (REG name union) and pay the monthly subscription through Applink. Learning counts only mistakes in their own plan that a doctor corrected, and later cases where the same mistake was possible but the plan was right. Danger signs, pregnancy and other reasons in the patient are never counted.</p>
          <div tabIndex={0} className="mt-3 relative overflow-x-auto rounded-[16px] border border-line bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line text-[13px] uppercase tracking-wide text-muted">
                <tr><th className={th}>Name</th><th className={th}>ID</th><th className={th}>Mobile</th><th className={th}>Union, upazila</th><th className={th}>Subscription</th><th className={th}>Cases (R / A / G)</th><th className={th}>Last case</th><th className={th}>Learning</th></tr>
              </thead>
              <tbody>
                {(villageDoctors ?? []).map((v) => (
                  <tr key={v.id} className="border-b border-line/60 last:border-0">
                    <td className="px-3 py-2.5 font-medium">{v.name}</td>
                    <td className="code px-3 py-2.5 text-[13px]">{v.code}</td>
                    <td className="code px-3 py-2.5 text-[13px]">{v.phone}</td>
                    <td className="px-3 py-2.5">{[v.union, v.upazila].filter(Boolean).join(", ") || "Not given"}</td>
                    <td className="px-3 py-2.5 capitalize">{v.subscription}</td>
                    <td className="px-3 py-2.5 tabular-nums">{v.cases.RED ?? 0} / {v.cases.AMBER ?? 0} / {v.cases.GREEN ?? 0}</td>
                    <td className="code whitespace-nowrap px-3 py-2.5 text-[13px] text-muted">{v.last_case?.replace("T", " ") ?? "None"}</td>
                    <td className="px-3 py-2.5 text-[13px]">
                      {v.learning.length ? v.learning.map((t) => (
                        <p key={t.topic}><span className="font-medium">{t.title}</span>: {t.mistakes} found, right in {t.right_since_last} later {t.right_since_last === 1 ? "case" : "cases"} since{t.repeated_after_lesson ? `, repeated ${t.repeated_after_lesson}×` : ""}</p>
                      )) : <span className="text-muted">No plan mistakes</span>}
                    </td>
                  </tr>
                ))}
                {villageDoctors && !villageDoctors.length && <tr><td colSpan={8} className="px-3 py-8 text-center text-muted">No village doctors yet.</td></tr>}
                {!villageDoctors && <tr><td colSpan={8} className="p-3"><Loading label="Loading village doctors"><CardSkeleton lines={1} /></Loading></td></tr>}
              </tbody>
            </table>
          </div>
        </section>

        <section aria-labelledby="pat-h" className="mt-8">
          <h2 id="pat-h" className="font-display text-lg font-semibold">Patients (Kemon Achen)</h2>
          <p className="mt-1 text-sm text-muted">Delete a patient&apos;s data only on a request you have checked is theirs. Cases stay as the doctors&apos; record, without the patient.</p>
          <ul className="mt-3 grid gap-2">
            {!patients && <Loading label="Loading patients"><CardSkeleton lines={1} /></Loading>}
            {patients?.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center gap-3 rounded-[14px] border border-line bg-white px-4 py-3">
                <span className="font-medium">{p.name || "Patient"}</span>
                <span className="code text-[13px] text-muted">{p.phone}</span>
                <span className="ml-auto">
                  <ConfirmButton label="Delete data" question={`Delete all Kemon Achen data for ${p.name || "this patient"}? This cannot be undone.`} confirmLabel="Yes, delete" onConfirm={() => run(`/admin/patients/${p.id}/delete`)} />
                </span>
              </li>
            ))}
            {patients && !patients.length && <li className="rounded-[14px] border border-dashed border-line px-4 py-6 text-center text-muted">No patients on Kemon Achen.</li>}
          </ul>
        </section>

        <section aria-labelledby="audit-h" className="mt-8">
          <h2 id="audit-h" className="font-display text-lg font-semibold">Audit log</h2>
          <div tabIndex={0} className="mt-3 relative overflow-x-auto rounded-[16px] border border-line bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line text-[13px] uppercase tracking-wide text-muted">
                <tr><th className={th}>Time</th><th className={th}>Kind</th><th className={th}>Actor</th><th className={th}>What happened</th></tr>
              </thead>
              <tbody>
                {(audit ?? []).map((r) => (
                  <tr key={r.id} className="border-b border-line/60 last:border-0">
                    <td className="code whitespace-nowrap px-3 py-2 text-[13px] text-muted">{r.at.replace("T", " ")}</td>
                    <td className="px-3 py-2 font-mono text-[13px] uppercase">{r.kind}</td>
                    <td className="whitespace-nowrap px-3 py-2">{r.actor}</td>
                    <td className="px-3 py-2 [overflow-wrap:anywhere]">{r.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </>
  );
}
