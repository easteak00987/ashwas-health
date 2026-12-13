"use client";

import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { SignIn, useMe } from "@/components/SignIn";
import { api, post, type AuditRow, type Me } from "@/lib/api";

type DoctorRow = Me & { created_at: string };
const STATUS: Record<Me["status"], string> = { pending: "Waiting", approved: "Approved", rejected: "Rejected" };

export default function AdminPage() {
  const { me, refresh, signOut } = useMe();
  const [doctors, setDoctors] = useState<DoctorRow[] | null>(null);
  const [audit, setAudit] = useState<AuditRow[] | null>(null);
  const [error, setError] = useState("");
  const isAdmin = me?.role === "admin";

  const load = useCallback(() => {
    api<DoctorRow[]>("/admin/doctors").then(setDoctors, (e) => setError(String(e)));
    api<AuditRow[]>("/audit?limit=200").then(setAudit, (e) => setError(String(e)));
  }, []);

  useEffect(() => {
    if (isAdmin) load();
  }, [isAdmin, load]);

  async function decide(id: number, approve: boolean) {
    try {
      await post(`/admin/doctors/${id}`, { approve });
      load();
    } catch (e) {
      setError(String(e));
    }
  }

  if (me === undefined) return <AppHeader />;
  if (me === null) {
    return (
      <>
        <AppHeader />
        <SignIn title="Ashwas admin" intro="Sign in with the admin mobile number." onDone={refresh} />
      </>
    );
  }
  if (!isAdmin) {
    return (
      <>
        <AppHeader />
        <main className="mx-auto w-full max-w-md flex-1 px-5 py-16">
          <h1 className="font-display text-3xl font-bold tracking-tight">Ashwas admin</h1>
          <p className="mt-3 text-muted">This account is not an admin.</p>
          <button onClick={signOut} className="mt-6 min-h-11 whitespace-nowrap rounded-[10px] border border-line px-4 text-sm">Sign out</button>
        </main>
      </>
    );
  }

  const th = "px-3 py-2 font-medium";
  return (
    <>
      <AppHeader />
      <main className="mx-auto w-full max-w-[1240px] flex-1 px-5 py-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="font-display text-2xl font-bold tracking-tight">Ashwas admin</h1>
          <button onClick={signOut} className="ml-auto min-h-11 whitespace-nowrap rounded-[10px] px-3 text-sm text-muted hover:text-ink">Sign out</button>
        </div>
        {error && <p role="alert" className="mt-3 text-sm text-verdict-red">{error}</p>}

        <section aria-labelledby="doc-h" className="mt-6">
          <h2 id="doc-h" className="font-display text-lg font-semibold">Doctors</h2>
          <p className="mt-1 text-sm text-muted">Check each BMDC number on the BMDC register before approving. Approved doctors can review and approve AMBER cases.</p>
          <div tabIndex={0} className="mt-3 relative overflow-x-auto rounded-[16px] border border-line bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
                <tr><th className={th}>Name</th><th className={th}>BMDC</th><th className={th}>Mobile</th><th className={th}>Status</th><th className={th}><span className="sr-only">Actions</span></th></tr>
              </thead>
              <tbody>
                {(doctors ?? []).map((d) => (
                  <tr key={d.id} className="border-b border-line/60 last:border-0">
                    <td className="px-3 py-2.5 font-medium">{d.name}</td>
                    <td className="code px-3 py-2.5 text-xs">{d.bmdc}</td>
                    <td className="code px-3 py-2.5 text-xs">{d.phone}</td>
                    <td className="px-3 py-2.5">{STATUS[d.status]}</td>
                    <td className="px-3 py-2.5">
                      <span className="flex flex-wrap justify-end gap-2">
                        {d.status !== "approved" && <button onClick={() => decide(d.id, true)} className="min-h-11 whitespace-nowrap rounded-[10px] bg-primary px-4 text-paper">Approve</button>}
                        {d.status !== "rejected" && <button onClick={() => decide(d.id, false)} className="min-h-11 whitespace-nowrap rounded-[10px] border border-line px-4">Reject</button>}
                      </span>
                    </td>
                  </tr>
                ))}
                {doctors && !doctors.length && <tr><td colSpan={5} className="px-3 py-8 text-center text-muted">No doctor accounts yet.</td></tr>}
              </tbody>
            </table>
          </div>
        </section>

        <section aria-labelledby="audit-h" className="mt-8">
          <h2 id="audit-h" className="font-display text-lg font-semibold">Audit log</h2>
          <div tabIndex={0} className="mt-3 relative overflow-x-auto rounded-[16px] border border-line bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
                <tr><th className={th}>Time</th><th className={th}>Kind</th><th className={th}>Actor</th><th className={th}>What happened</th></tr>
              </thead>
              <tbody>
                {(audit ?? []).map((r) => (
                  <tr key={r.id} className="border-b border-line/60 last:border-0">
                    <td className="code whitespace-nowrap px-3 py-2 text-xs text-muted">{r.at.replace("T", " ")}</td>
                    <td className="px-3 py-2 font-mono text-xs uppercase">{r.kind}</td>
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
