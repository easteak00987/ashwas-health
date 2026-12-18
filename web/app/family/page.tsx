"use client";

import { Check, Minus, Send, X } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { Odometer } from "@/components/Motion";
import { SignIn, useMe } from "@/components/SignIn";
import { AccountPanel, CardSkeleton, ConfirmButton, Loading } from "@/components/ui";
import { useStatus } from "@/lib/status";
import { SmsBubble } from "@/components/SmsBubble";
import { VerdictBadge } from "@/components/VerdictBadge";
import { api, post, type DoseStatus, type KaPatient, type KaPatientRow, type Me } from "@/lib/api";
import { CHECKIN_LABEL } from "@/lib/format";

const DOSE: Record<DoseStatus, { label: string; cls: string; Icon?: typeof Check }> = {
  taken: { label: "Taken", cls: "bg-primary text-paper", Icon: Check },
  missed: { label: "No reply", cls: "border-2 border-ink/70 text-ink", Icon: X },
  sent: { label: "Reminder sent", cls: "border-2 border-dashed border-primary text-primary" },
  pending: { label: "Reminder sent", cls: "border-2 border-dashed border-primary text-primary" },
  failed: { label: "SMS unconfirmed", cls: "border border-ink text-ink", Icon: X },
  skipped: { label: "Not sent", cls: "bg-line text-muted", Icon: Minus },
  upcoming: { label: "Upcoming", cls: "border border-line text-muted" },
};

const day = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { weekday: "short" });
const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit" });

export default function FamilyPage() {
  const { me, refresh, signOut } = useMe();
  const { status } = useStatus();
  const [patients, setPatients] = useState<KaPatientRow[] | null>(null);
  const [id, setId] = useState<number | null>(null);
  const [data, setData] = useState<KaPatient | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const ps = (await api<KaPatientRow[]>("/kemon/patients")).filter((p) => p.enrolled);
      setPatients(ps);
      const pid = id ?? ps[0]?.id;
      if (pid) setData(await api<KaPatient>(`/kemon/patients/${pid}`));
      setError("");
    } catch (e) {
      setError(String(e));
    }
  }, [id]);

  useEffect(() => {
    if (!me || me.role === "village" || me.status !== "approved") return;
    const first = setTimeout(load); // after this render, not inside it
    const t = setInterval(load, 3000);
    return () => {
      clearTimeout(first);
      clearInterval(t);
    };
  }, [load, me]);

  if (me === null) {
    return (
      <>
        <AppHeader />
        <SignIn demo="play scenario 5 on Try it first, then sign in as the son with 01710000003. The code fills in by itself." title="Kemon Achen" intro="Sign in with the mobile number the village doctor gave as the family contact. You will see only your own relative." onDone={refresh} />
      </>
    );
  }

  if (me && (me.role === "village" || me.status !== "approved")) {
    return (
      <>
        <AppHeader />
        <main id="main" className="mx-auto max-w-md px-5 py-16">
          <h1 className="font-display text-3xl font-bold">Family view</h1>
          <p className="my-4">Sign in with the registered family contact number to see a relative&apos;s reminders.</p>
          {me.role === "village" && <Link href="/vd" className="mr-5 underline">Open my cases</Link>}
          <button onClick={signOut} className="min-h-11 underline">Sign out</button>
        </main>
      </>
    );
  }

  async function sendSummary() {
    if (!data) return;
    setSending(true);
    try {
      await post("/kemon/summary", { patient_id: data.patient.id });
      await load();
    } catch (e) {
      setError(String(e));
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <AppHeader />
      <main id="main" className="mx-auto w-full max-w-[880px] flex-1 px-5 py-8">
        {me && <p className="mb-4 flex justify-end"><button onClick={signOut} className="-mr-3 min-h-11 whitespace-nowrap rounded-[10px] px-3 text-sm text-muted hover:text-ink">Sign out</button></p>}
        {error && <p role="alert" className="mb-4 text-sm text-verdict-red-strong">Cannot reach Ashwas: {error}</p>}
        {patients === null ? (
          <Loading label="Loading Kemon Achen">
            <div className="h-44 animate-pulse rounded-[20px] bg-ink/90" />
            <CardSkeleton lines={2} className="p-5" />
            <div className="grid gap-2 md:grid-cols-2"><CardSkeleton className="p-5" /><CardSkeleton className="p-5" /></div>
          </Loading>
        ) : !patients.length || !data ? (
          <div className="mx-auto max-w-md py-16 text-center">
            <h1 className="font-display text-[32px] font-bold tracking-tight">Kemon Achen</h1>
            <p className="mt-3 text-muted">
              Nobody linked to your number is on Kemon Achen yet. It starts when the village doctor enrols your relative and they agree by SMS.
              {status?.env === "sandbox" && <> To see it work, play scenario 5 in <Link href="/try" className="text-primary underline">Try it</Link>.</>}
            </p>
            {me && <div className="mt-10 text-left"><AccountPanel me={me} onChanged={refresh} onGone={refresh} /></div>}
          </div>
        ) : (
          <>
            <FamilyView data={data} patients={patients} onPick={setId} onSummary={sendSummary} sending={sending} />
            {me && <Leave me={me} data={data} onStopped={load} onChanged={refresh} />}
          </>
        )}
      </main>
    </>
  );
}

function Leave({ me, data, onStopped, onChanged }: { me: Me; data: KaPatient; onStopped: () => void; onChanged: () => void }) {
  const [error, setError] = useState("");
  const name = data.patient.name;
  return (
    <div className="mt-6 grid items-start gap-6 md:grid-cols-2">
      <section aria-labelledby="stop-h" className="rounded-[16px] border border-line bg-white p-5">
        <h2 id="stop-h" className="font-display text-lg font-semibold">Stop Kemon Achen</h2>
        <p className="mt-1 text-sm text-muted">No more reminders, check-ins, alerts or summaries for {name}. Only the village doctor can start it again. {name} can also reply STOP to any Kemon Achen SMS.</p>
        <div className="mt-3">
          <ConfirmButton
            label={`Stop reminders for ${name}`}
            question={`Stop all Kemon Achen SMS for ${name}?`}
            confirmLabel="Yes, stop"
            onConfirm={() => post(`/kemon/patients/${data.patient.id}/stop`).then(onStopped, (e) => setError(String(e).replace(/^Error: \d+: /, "")))}
          />
        </div>
        {error && <p role="alert" className="mt-2 text-sm text-verdict-red-strong">{error}</p>}
      </section>
      <AccountPanel me={me} onChanged={onChanged} onGone={onChanged} />
    </div>
  );
}

function FamilyView({ data, patients, onPick, onSummary, sending }: {
  data: KaPatient; patients: KaPatientRow[]; onPick: (id: number) => void; onSummary: () => void; sending: boolean;
}) {
  const { patient, adherence } = data;
  const today = data.now.slice(0, 10);
  return (
    <div className="grid gap-6">
      <section className="relative overflow-hidden rounded-[20px] bg-ink px-6 py-7 text-paper">
        <div className="dither-dark pointer-events-none absolute inset-0 opacity-60" aria-hidden />
        <div className="relative">
          <p className="text-[13px] font-semibold uppercase tracking-[0.16em] text-accent">Kemon Achen · family view</p>
          <h1 className="mt-2 font-display text-[32px] font-bold tracking-tight">
            Kemon achen, <em className="font-serif font-normal">{patient.name}?</em>
          </h1>
          <p className="mt-3 text-lg text-paper/80">
            {adherence.due ? (
              <>Took <strong className="text-paper"><Odometer value={adherence.taken} /> of {adherence.due}</strong> reminded doses in the last 7 days.</>
            ) : (
              <>Reminders start at the next dose time.</>
            )}
          </p>
          {patients.length > 1 && (
            <label className="mt-4 flex items-center gap-2 text-sm text-paper/70">
              Showing
              <select value={patient.id} onChange={(e) => onPick(Number(e.target.value))} className="min-h-11 rounded-[10px] bg-white/10 px-3 text-paper">
                {patients.map((p) => <option key={p.id} value={p.id} className="text-ink">{p.name}</option>)}
              </select>
            </label>
          )}
        </div>
      </section>

      <section aria-labelledby="week-h" className="rounded-[16px] border border-line bg-white p-5">
        <h2 id="week-h" className="font-display text-lg font-semibold">This week</h2>
        <ol className="mt-4 grid grid-cols-7 gap-1.5 text-center">
          {data.week.map((d) => (
            <li key={d.date} className={`rounded-xl px-1 py-2 ${d.date === today ? "bg-primary-soft" : ""}`}>
              <span className="block text-[13px] font-medium text-muted">{day(d.date)}</span>
              <span className="mt-2 flex min-h-8 flex-col items-center gap-1.5">
                {d.doses.map((dose) => {
                  const st = DOSE[dose.status];
                  return (
                    <span key={dose.id} title={`${dose.at.slice(11, 16)}: ${st.label}`} className={`grid size-7 place-items-center rounded-full ${st.cls}`}>
                      {st.Icon && <st.Icon className="size-3.5" aria-hidden />}
                      <span className="sr-only">{dose.at.slice(11, 16)} {st.label}</span>
                    </span>
                  );
                })}
              </span>
            </li>
          ))}
        </ol>
        <ul className="mt-4 flex flex-wrap gap-x-4 gap-y-1.5 text-[13px] text-muted" aria-label="Legend">
          {(["taken", "missed", "sent", "failed", "upcoming"] as DoseStatus[]).map((k) => (
            <li key={k} className="flex items-center gap-1.5">
              <span className={`size-3.5 rounded-full ${DOSE[k].cls}`} aria-hidden /> {DOSE[k].label}
            </li>
          ))}
        </ul>
      </section>

      <div className="grid gap-6 md:grid-cols-2">
        <section aria-labelledby="sum-h" className="rounded-[16px] border border-line bg-white p-5">
          <div className="flex items-center gap-2">
            <h2 id="sum-h" className="font-display text-lg font-semibold">Weekly summary</h2>
            <span className="rounded bg-ink px-1 font-mono text-[10px] text-paper">AI</span>
          </div>
          {data.summary ? (
            <>
              <div className="mt-3 rounded-xl bg-line/50 p-2"><SmsBubble text={data.summary.text} /></div>
              <p className="mt-1 text-[13px] text-muted">Sent by SMS {when(data.summary.at)}</p>
            </>
          ) : (
            <p className="mt-3 text-muted">The summary comes by SMS every Friday evening.</p>
          )}
          <button onClick={onSummary} disabled={sending} className="mt-4 inline-flex min-h-11 items-center gap-1.5 rounded-[10px] border border-line px-4 text-sm hover:border-primary disabled:opacity-50">
            <Send className="size-4" aria-hidden /> {sending ? "Sending…" : "Send summary now"}
          </button>
        </section>

        <section aria-labelledby="alerts-h" className="rounded-[16px] border border-line bg-white p-5">
          <h2 id="alerts-h" className="font-display text-lg font-semibold">Alerts</h2>
          {data.alerts.length ? (
            <ul className="mt-3 grid gap-3">
              {data.alerts.filter((a, i, all) => all.findIndex((b) => b.text === a.text) === i).slice(0, 4).map((a) => (
                <li key={a.at + a.text} className="grid gap-1">
                  <span className="flex items-center gap-2">
                    <VerdictBadge verdict={a.level} size="sm" label={a.level === "RED" ? "Go to hospital" : "Check in"} />
                    <span className="text-[13px] text-muted">{when(a.at)}</span>
                  </span>
                  <p className="text-sm">{a.text}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-muted">No alerts. You get an SMS if a dose is missed twice or {patient.name} feels unwell.</p>
          )}
        </section>

        <section aria-labelledby="ci-h" className="rounded-[16px] border border-line bg-white p-5">
          <h2 id="ci-h" className="font-display text-lg font-semibold">Recent check-ins</h2>
          {data.checkins.length ? (
            <ul className="mt-3 divide-y divide-line">
              {data.checkins.slice(0, 6).map((c) => (
                <li key={c.at + c.answer} className="flex items-baseline justify-between gap-3 py-2">
                  <span>{CHECKIN_LABEL[c.category] ?? c.category}</span>
                  <span className="shrink-0 text-[13px] text-muted">{when(c.at)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-muted">No replies yet.</p>
          )}
        </section>

        <section aria-labelledby="rd-h" className="rounded-[16px] border border-line bg-white p-5">
          <h2 id="rd-h" className="font-display text-lg font-semibold">Readings and medicines</h2>
          {data.readings.length ? (
            <ul className="mt-3 grid gap-2">
              {data.readings.slice(0, 4).map((r) => (
                <li key={r.at} className="flex items-center justify-between gap-2">
                  <span className="font-mono text-sm">{r.kind === "bp" ? `BP ${r.value1}/${r.value2}` : r.kind === "spo2" ? `Oxygen ${r.value1}%` : r.kind === "temp" ? `Temperature ${r.value1}°F` : `Sugar ${r.value1} mmol/L`}</span>
                  <span className="flex items-center gap-2">
                    {r.verdict !== "GREEN" && <VerdictBadge verdict={r.verdict} size="sm" label={r.verdict === "RED" ? "Danger" : "High"} />}
                    <span className="text-[13px] text-muted">{when(r.at)}</span>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-sm text-muted">{patient.name} can enter BP or sugar from any phone by USSD.</p>
          )}
          <h3 className="mt-5 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">Medicines</h3>
          <ul className="mt-2 grid gap-1 font-mono text-[13px]">
            {data.medicines.map((m) => <li key={m}>{m}</li>)}
            {!data.medicines.length && <li className="font-sans text-sm text-muted">Waiting for the village doctor to confirm what was given.</li>}
          </ul>
        </section>
      </div>
    </div>
  );
}
