"use client";

import { AnimatePresence, motion } from "motion/react";
import { Inbox, LogOut, Search } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { RulesFooter } from "@/components/doctor/RulesFooter";
import { useStatus } from "@/lib/status";
import { VerdictBadge } from "@/components/VerdictBadge";
import { CaseDetail } from "@/components/doctor/CaseDetail";
import { ALERT_MS, CaseAlerts, type CaseAlert } from "@/components/doctor/CaseAlerts";
import { Signals, signalCount, type SignalData } from "@/components/doctor/Signals";
import { SignIn, useMe } from "@/components/SignIn";
import { AccountPanel, CardSkeleton, Loading } from "@/components/ui";
import { api, type AuditRow, type CaseRow, type KaPatientRow, type Verdict } from "@/lib/api";
import { CHECKIN_LABEL, ago, patientLine, pretty, waited } from "@/lib/format";

type Tab = "queue" | "kemon" | "signals" | "audit" | "account";
const TAB_LABEL: Record<Tab, string> = { queue: "Review queue", kemon: "Kemon Achen", signals: "Signals", audit: "Audit log", account: "Account" };
const STATUS_LABEL: Record<string, string> = { amber_pending: "Needs review", approved: "Approved", green: "Sent", red: "Referred" };

export default function DoctorPage() {
  const { me: doctor, refresh, signOut } = useMe();
  const { status } = useStatus();
  const [tab, setTab] = useState<Tab>("queue");
  const [results,setResults]=useState<{code:string;test:string;result:string}[]>([]);
  const [cases, setCases] = useState<CaseRow[] | null>(null);
  const [filter, setFilter] = useState<"review" | "all">("review");
  const [query, setQuery] = useState("");
  const [verdict, setVerdict] = useState<Verdict | "">("");
  const [selected, setSelected] = useState<number | null>(null);
  const [toasts, setToasts] = useState<{ id: number; text: string; ok?: boolean }[]>([]);
  const seen = useRef<Map<number, string> | null>(null); // case id -> updated_at already shown; null until the first load
  const [alerts, setAlerts] = useState<CaseAlert[]>([]);
  const [desktop, setDesktop] = useState<NotificationPermission | "unsupported">(() =>
    typeof window !== "undefined" && "Notification" in window ? Notification.permission : "unsupported");
  const [fresh, setFresh] = useState<Set<number>>(new Set());
  const [error, setError] = useState("");

  function notify(list: Omit<CaseAlert, "id">[]) {
    for (const a of list) {
      const id = Date.now() + Math.random();
      setAlerts((all) => [{ ...a, id }, ...all].slice(0, 4));
      setTimeout(() => setAlerts((all) => all.filter((x) => x.id !== id)), ALERT_MS[a.kind]);
      if (document.hidden && "Notification" in window && Notification.permission === "granted") new Notification(a.title, { body: a.body, tag: `case-${a.caseId}` });
    }
  }

  const load = useCallback(() => {
    api<{code:string;test:string;result:string}[]>("/followups").then(setResults,()=>setResults([]));
    api<CaseRow[]>("/cases").then((cs) => {
      const before = seen.current;
      seen.current = new Map(cs.map((c) => [c.id, c.updated_at]));
      if (before) {
        const arrived = cs.filter((c) => !before.has(c.id) && (c.status === "amber_pending" || c.status === "red"));
        const answered = cs.filter((c) => c.status === "amber_pending" && before.has(c.id) && before.get(c.id) !== c.updated_at);
        const where = (c: CaseRow) => `${patientLine(c.patient)} · ${c.village_doctor}, ${c.union}`;
        notify([
          ...arrived.map((c) => c.status === "red"
            ? { caseId: c.id, kind: "red" as const, title: `Emergency in ${c.union}: refer-now sent`, body: `${where(c)} · ${[...c.danger_signs].map(pretty).join(", ")}` }
            : { caseId: c.id, kind: "amber" as const, title: `New case to review · ${c.code}`, body: where(c) }),
          ...answered.map((c) => ({ caseId: c.id, kind: "answer" as const, title: `${c.village_doctor} answered · ${c.code}`, body: "Their reply is in the conversation." })),
        ]);
        setFresh(new Set(arrived.map((c) => c.id)));
        if (arrived.length) setTimeout(() => setFresh(new Set()), 2500);
      }
      setCases(cs);
      setError("");
    }, (e) => setError(String(e)));
  }, []);

  const ready = doctor?.status === "approved" && doctor.role === "doctor";
  useEffect(() => {
    if (!ready) return;
    load();
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [load, ready]);

  const [signals, setSignals] = useState(0);
  useEffect(() => {
    if (!ready) return;
    const check = () => api<SignalData>("/signals").then((d) => setSignals(signalCount(d)), () => {});
    check();
    const t = setInterval(check, 60000);
    return () => clearInterval(t);
  }, [ready]);

  function toast(text: string, ok?: boolean) {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, text, ok }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4000);
  }

  if (doctor === undefined) {
    return (
      <>
        <AppHeader />
        <main id="main" className="mx-auto w-full max-w-md flex-1 px-5 py-16"><Loading><CardSkeleton lines={4} /></Loading></main>
      </>
    );
  }

  if (!doctor) {
    return (
      <>
        <AppHeader />
        <SignIn demo="sign in as the demo doctor with 01710000091. No SMS is sent; the code fills in by itself." title="Ashwas Doctor" intro="Sign in with your mobile number to review AMBER cases. Every action is recorded with your name and BMDC number." allowSignup onDone={refresh} />
      </>
    );
  }

  if (!ready) {
    return (
      <>
        <AppHeader />
        <main id="main" className="mx-auto w-full max-w-md flex-1 px-5 py-16">
          <h1 className="font-display text-[32px] font-bold tracking-tight">Ashwas Doctor</h1>
          <p className="mt-3 text-muted">
            {doctor.role === "village"
              ? "Your village doctor account can submit cases. The review queue is for approved MBBS doctors."
              : doctor.role === "patient"
              ? "This account is for your own medicines and check-ins. The review queue is for registered MBBS doctors."
              : doctor.role === "family"
              ? "This account is for the family view. The review queue is for registered MBBS doctors."
              : doctor.status === "pending"
                ? "Thanks for signing up. What happens next: an admin checks your BMDC number on the BMDC register, usually within a day. You get an SMS when your account is approved, and then you can review cases here."
                : "This account cannot review cases. Contact the Ashwas team if you think this is a mistake."}
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            {doctor.role === "village" && <a href="/vd" className="inline-flex min-h-11 items-center rounded-[10px] bg-primary px-5 text-paper">Open my cases</a>}
            {doctor.role === "patient" && <a href="/patient" className="inline-flex min-h-11 items-center whitespace-nowrap rounded-[10px] bg-primary px-5 font-medium text-paper">Open my medicines</a>}
            {doctor.role === "family" && <a href="/family" className="inline-flex min-h-11 items-center whitespace-nowrap rounded-[10px] bg-primary px-5 font-medium text-paper">Open family view</a>}
            <button onClick={signOut} className="min-h-11 whitespace-nowrap rounded-[10px] border border-line px-4 text-sm">Sign out</button>
          </div>
        </main>
      </>
    );
  }

  const q = query.trim().toLowerCase();
  const shown = (cases ?? []).filter((c) =>
    (filter === "all" || c.status === "amber_pending") && (!verdict || c.verdict === verdict) &&
    (!q || c.code.toLowerCase().includes(q) || c.union.toLowerCase().includes(q)));
  const pendingCount = (cases ?? []).filter((c) => c.status === "amber_pending").length;
  const activeId = selected ?? shown[0]?.id ?? null;

  return (
    <>
      <AppHeader waiting={pendingCount} />
      <main id="main" className="mx-auto w-full max-w-[1240px] flex-1 px-5 py-6">
        {results.map(r=><p className="mb-3 rounded-xl border border-line p-3" key={r.code}>For your review · {r.code} · {r.test.toUpperCase()} · {r.result}</p>)}
        <div className="no-print flex flex-wrap items-center gap-3">
          <h1 className="font-display text-2xl font-bold tracking-tight">Ashwas Doctor</h1>
          {status && !status.rules_signed_off && (
            <span className="whitespace-nowrap rounded-full border border-line bg-white px-3 py-1 text-[13px] text-muted">Rules awaiting clinical sign-off</span>
          )}
          <div role="tablist" aria-label="Dashboard" className="flex flex-wrap gap-1 rounded-[12px] bg-primary-soft/60 p-1 text-sm">
            {(Object.keys(TAB_LABEL) as Tab[]).map((t) => (
              <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)} className="whitespace-nowrap rounded-[9px] px-3 py-1.5 aria-selected:bg-white aria-selected:font-medium aria-selected:shadow-sm">
                {TAB_LABEL[t]}{t === "queue" && pendingCount ? ` (${pendingCount})` : ""}{t === "signals" && signals ? ` (${signals})` : ""}
              </button>
            ))}
          </div>
          <div className="ml-auto flex items-center gap-2 text-sm">
            {desktop === "default" && (
              <button onClick={() => Notification.requestPermission().then(setDesktop)} className="min-h-9 whitespace-nowrap rounded-full border border-line bg-white px-3 text-[13px]">
                Alert me when this tab is in the background
              </button>
            )}
            <span className="text-right leading-tight">
              <span className="block font-medium">{doctor.name}</span>
              {doctor.bmdc && <span className="code text-[13px] text-muted">BMDC {doctor.bmdc}</span>}
            </span>
            <button
              onClick={signOut}
              aria-label="Sign out"
              className="-mr-3.5 grid size-11 place-items-center rounded-[10px] text-muted hover:bg-primary-soft hover:text-ink"
            >
              <LogOut className="size-4" />
            </button>
          </div>
        </div>
        {error && <p role="alert" className="mt-3 text-sm text-verdict-red-strong">Cannot reach the backend: {error}</p>}

        {tab === "queue" ? (
          <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-[minmax(300px,380px)_minmax(0,1fr)]">
            <section aria-label="Cases" className="no-print">
              <div className="mb-2 flex flex-wrap gap-2 text-sm">
                <label className="relative min-w-0 flex-1 basis-40">
                  <span className="sr-only">Search by case code or union</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
                  <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Case code or union" className="min-h-11 w-full rounded-[10px] border border-line bg-white pl-9 pr-3" />
                </label>
                <label>
                  <span className="sr-only">Verdict</span>
                  <select value={verdict} onChange={(e) => setVerdict(e.target.value as Verdict | "")} className="min-h-11 rounded-[10px] border border-line bg-white px-3">
                    <option value="">All verdicts</option>
                    <option value="RED">RED</option>
                    <option value="AMBER">AMBER</option>
                    <option value="GREEN">GREEN</option>
                  </select>
                </label>
              </div>
              <div className="mb-2 flex gap-1 text-sm">
                {(["review", "all"] as const).map((f) => (
                  <button key={f} onClick={() => setFilter(f)} aria-pressed={filter === f} className="min-h-9 whitespace-nowrap rounded-full border border-line px-3 py-1 aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-paper">
                    {f === "review" ? "Needs review" : "All cases"}
                  </button>
                ))}
              </div>
              {cases === null ? (
                <Loading label="Loading cases"><CardSkeleton /><CardSkeleton /><CardSkeleton /></Loading>
              ) : shown.length === 0 ? (
                <div className="grid place-items-center gap-2 rounded-[16px] border border-dashed border-line p-10 text-center text-muted">
                  <Inbox className="size-6" aria-hidden />
                  <p>{q || verdict ? "No case matches. Clear the search or pick another verdict." : filter === "review" ? "No cases waiting. New AMBER cases appear here within seconds." : "No cases yet."}</p>
                  {(q || verdict) && <button onClick={() => { setQuery(""); setVerdict(""); }} className="min-h-11 whitespace-nowrap rounded-[10px] px-3 text-sm text-primary underline">Clear search</button>}
                  {status?.env === "sandbox" && <p className="text-sm">Send one from <a href="/try" className="text-primary underline">Try it</a>.</p>}
                </div>
              ) : (
                <motion.ul layout className="grid gap-2">
                  <AnimatePresence initial={false}>
                    {shown.map((c) => (
                      <motion.li key={c.id} layout initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
                        <button
                          onClick={() => setSelected(c.id)}
                          aria-current={activeId === c.id ? "true" : undefined}
                          className={`${fresh.has(c.id) ? "fresh-case " : ""}w-full rounded-[14px] border border-line bg-white p-3 text-left hover:border-primary/50 aria-[current=true]:border-primary aria-[current=true]:ring-1 aria-[current=true]:ring-primary`}
                        >
                          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                            {c.verdict && <span className="whitespace-nowrap"><VerdictBadge verdict={c.verdict} size="sm" label={STATUS_LABEL[c.status] ?? c.status} /></span>}
                            <span className="ml-auto font-mono text-[13px] text-muted">{c.code} · {c.status === "amber_pending" ? `Waiting ${waited(c.created_at)}` : ago(c.created_at)}</span>
                          </div>
                          <p className="mt-1.5 font-medium">{patientLine(c.patient)}</p>
                          <p className="truncate text-sm text-muted">{[...c.danger_signs, ...c.symptoms].map(pretty).join(", ") || c.raw_text}</p>
                          <p className="text-[13px] text-muted">{c.village_doctor}, {c.union}</p>
                        </button>
                      </motion.li>
                    ))}
                  </AnimatePresence>
                </motion.ul>
              )}
            </section>
            <div>{activeId ? <CaseDetail key={activeId} id={activeId} version={cases?.find((c) => c.id === activeId)?.updated_at} onChanged={load} toast={toast} /> : null}</div>
          </div>
        ) : tab === "kemon" ? (
          <KemonAchenList />
        ) : tab === "signals" ? (
          <Signals />
        ) : tab === "account" ? (
          <div className="mt-5 max-w-2xl"><AccountPanel me={doctor} onChanged={refresh} onGone={refresh} /></div>
        ) : (
          <AuditTable />
        )}
      </main>
      <RulesFooter status={status} />

      <CaseAlerts alerts={alerts} onClose={(id) => setAlerts((all) => all.filter((x) => x.id !== id))} onOpen={(caseId) => { setTab("queue"); setFilter("all"); setSelected(caseId); }} />
      <div className="pointer-events-none fixed bottom-5 right-5 z-50 grid gap-2" aria-live="polite">
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div key={t.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }} className="flex items-center gap-2 rounded-[12px] bg-ink px-4 py-3 text-sm text-paper shadow-[0_10px_24px_-8px_rgb(12_18_16/0.45)]">
              {t.ok && (
                <svg viewBox="0 0 24 24" className="tick size-4 shrink-0 text-accent" aria-hidden>
                  <path d="M5 12.5l4.5 4.5L19 7.5" pathLength={1} fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              )}
              {t.text}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </>
  );
}

function AuditTable() {
  const [rows, setRows] = useState<AuditRow[] | null>(null);
  const [kind, setKind] = useState("");
  useEffect(() => {
    api<AuditRow[]>("/audit?limit=500").then(setRows, () => setRows([]));
  }, []);
  const kinds = [...new Set((rows ?? []).map((r) => r.kind))].sort();
  const shown = (rows ?? []).filter((r) => !kind || r.kind === kind);
  return (
    <section className="mt-5" aria-label="Audit log">
      <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
        <label htmlFor="kind">Show</label>
        <select id="kind" value={kind} onChange={(e) => setKind(e.target.value)} className="min-h-11 rounded-[10px] border border-line bg-white px-3">
          <option value="">everything</option>
          {kinds.map((k) => <option key={k}>{k}</option>)}
        </select>
        <span className="text-muted">Every message in and out, rule fired, AI call and doctor action.</span>
      </div>
      <div tabIndex={0} className="relative overflow-x-auto rounded-[16px] border border-line bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-line text-[13px] uppercase tracking-wide text-muted">
            <tr><th className="px-3 py-2 font-medium">Time</th><th className="px-3 py-2 font-medium">Kind</th><th className="px-3 py-2 font-medium">Actor</th><th className="px-3 py-2 font-medium">What happened</th><th className="px-3 py-2 font-medium">Case</th></tr>
          </thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.id} className="border-b border-line/60 last:border-0">
                <td className="whitespace-nowrap px-3 py-2 font-mono text-[13px] text-muted">{r.at.replace("T", " ")}</td>
                <td className="px-3 py-2 font-mono text-[13px] uppercase">{r.kind}</td>
                <td className="whitespace-nowrap px-3 py-2">{r.actor}</td>
                <td className="px-3 py-2">{r.summary}</td>
                <td className="px-3 py-2 font-mono text-[13px] text-muted">{r.case_id ?? ""}</td>
              </tr>
            ))}
            {rows && !shown.length && <tr><td colSpan={5} className="px-3 py-8 text-center text-muted">No entries yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function KemonAchenList() {
  const [rows, setRows] = useState<KaPatientRow[] | null>(null);
  useEffect(() => {
    const load = () => api<KaPatientRow[]>("/kemon/patients").then(setRows, () => setRows([]));
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);
  return (
    <section className="mt-5" aria-label="Kemon Achen patients">
      <p className="mb-3 text-sm text-muted">Patients on daily reminders after a final plan. Alerts go to the family and the village doctor by SMS.</p>
      <div tabIndex={0} className="relative overflow-x-auto rounded-[16px] border border-line bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-line text-[13px] uppercase tracking-wide text-muted">
            <tr><th className="px-3 py-2 font-medium">Patient</th><th className="px-3 py-2 font-medium">Village doctor</th><th className="px-3 py-2 font-medium">Doses (7 days)</th><th className="px-3 py-2 font-medium">Last check-in</th><th className="px-3 py-2 font-medium">Latest alert</th></tr>
          </thead>
          <tbody>
            {(rows ?? []).map((p) => (
              <tr key={p.id} className="border-b border-line/60 align-top last:border-0">
                <td className="px-3 py-2.5">
                  <span className="block font-medium">{p.name}{p.age_years ? `, ${p.age_years} y` : ""}</span>
                  <span className="font-mono text-[13px] text-muted">{p.phone}{p.enrolled ? "" : " · consent pending"}</span>
                </td>
                <td className="px-3 py-2.5">{p.village_doctor ?? "—"}</td>
                <td className="px-3 py-2.5 font-mono">{p.due ? `${p.taken}/${p.due}` : "—"}</td>
                <td className="px-3 py-2.5">{p.last_checkin ? <>{CHECKIN_LABEL[p.last_checkin.category] ?? p.last_checkin.category} <span className="text-[13px] text-muted">· {ago(p.last_checkin.at)}</span></> : "—"}</td>
                <td className="max-w-sm px-3 py-2.5">
                  {p.last_alert ? (
                    <span className="grid justify-items-start gap-1">
                      <VerdictBadge verdict={p.last_alert.level} size="sm" label={p.last_alert.level === "RED" ? "Refer now" : "Check in"} />
                      <span className="text-[13px]">{p.last_alert.text}</span>
                    </span>
                  ) : "—"}
                </td>
              </tr>
            ))}
            {rows && !rows.length && <tr><td colSpan={5} className="px-3 py-8 text-center text-muted">No patients yet. Kemon Achen starts when a village doctor sends KA after a final plan.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}
