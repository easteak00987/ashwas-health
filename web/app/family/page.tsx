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
import { useT } from "@/lib/i18n";

const DOSE: Record<DoseStatus, { label: "taken" | "missed" | "sent" | "failed" | "skipped" | "upcoming"; cls: string; Icon?: typeof Check }> = {
  taken: { label: "taken", cls: "bg-primary text-paper dose-taken", Icon: Check },
  missed: { label: "missed", cls: "border-2 border-ink/70 text-ink", Icon: X },
  sent: { label: "sent", cls: "border-2 border-dashed border-primary text-primary" },
  pending: { label: "sent", cls: "border-2 border-dashed border-primary text-primary" },
  failed: { label: "failed", cls: "border border-ink text-ink", Icon: X },
  skipped: { label: "skipped", cls: "bg-line text-muted", Icon: Minus },
  upcoming: { label: "upcoming", cls: "border border-line text-muted" },
};

const day = (iso: string, locale: string) => new Date(iso).toLocaleDateString(locale, { weekday: "short" });
const when = (iso: string, locale: string) => new Date(iso).toLocaleString(locale, { weekday: "short", hour: "2-digit", minute: "2-digit" });

export default function FamilyPage() {
  const { me, refresh, signOut } = useMe();
  const { status } = useStatus();
  const [patients, setPatients] = useState<KaPatientRow[] | null>(null);
  const [id, setId] = useState<number | null>(null);
  const [data, setData] = useState<KaPatient | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const dict = useT();
  const t = dict.family;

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
        <SignIn demo={t.demo} title="Kemon Achen" intro={t.intro} onDone={refresh} />
      </>
    );
  }

  if (me && (me.role === "village" || me.status !== "approved")) {
    return (
      <>
        <AppHeader />
        <main id="main" className="mx-auto max-w-md px-5 py-16">
          <h1 className="font-display text-3xl font-bold">{t.title}</h1>
          <p className="my-4">{t.useFamilyNumber}</p>
          {me.role === "village" && <Link href="/vd" className="mr-5 underline">{t.openCases}</Link>}
          <button onClick={signOut} className="min-h-11 underline">{dict.common.signOut}</button>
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
        {me && <p className="mb-4 flex justify-end"><button onClick={signOut} className="-mr-3 min-h-11 whitespace-nowrap rounded-[10px] px-3 text-sm text-muted hover:text-ink">{dict.common.signOut}</button></p>}
        {error && <p role="alert" className="mb-4 text-sm text-verdict-red-strong">{t.unreachable} {error}</p>}
        {patients === null ? (
          <Loading label={t.loading}>
            <div className="h-44 shimmer rounded-[20px] bg-ink/90" />
            <CardSkeleton lines={2} className="p-5" />
            <div className="grid gap-2 md:grid-cols-2"><CardSkeleton className="p-5" /><CardSkeleton className="p-5" /></div>
          </Loading>
        ) : !patients.length || !data ? (
          <div className="mx-auto max-w-md py-16 text-center">
            <h1 className="font-display text-[32px] font-bold tracking-tight">Kemon Achen</h1>
            <p className="mt-3 text-muted">
              {t.nobody}
              {status?.env === "sandbox" && <> {t.seeItWork} <Link href="/try" className="text-primary underline">{dict.header.nav.try}</Link>.</>}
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
  const dict = useT();
  const t = dict.family;
  return (
    <div className="mt-10 grid items-start gap-x-12 gap-y-10 md:grid-cols-2">
      <section aria-labelledby="stop-h" className="reveal border-t border-line pt-5">
        <h2 id="stop-h" className="font-display text-lg font-semibold">{t.stopTitle}</h2>
        <p className="mt-1 text-sm text-muted">{t.stopText(name)}</p>
        <div className="mt-3">
          <ConfirmButton
            label={t.stopButton(name)}
            question={t.stopQ(name)}
            confirmLabel={dict.patient.stopYes}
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
  const dict = useT();
  const t = dict.family;
  const locale = dict.common.locale;
  return (
    <div className="grid gap-6">
      <section className="relative overflow-hidden rounded-[20px] bg-ink px-6 py-7 text-paper">
        <div className="dither-dark pointer-events-none absolute inset-0 opacity-60" aria-hidden />
        <div className="relative">
          <p className="text-[13px] font-semibold uppercase tracking-[0.16em] text-accent">{t.eyebrow}</p>
          <h1 className="mt-2 font-display text-[32px] font-bold tracking-tight">
            {dict.patient.hello} <em className="font-serif font-normal">{patient.name}?</em>
          </h1>
          <p className="mt-3 text-lg text-paper/80">
            {adherence.due ? t.took(<Odometer value={adherence.taken} />, adherence.due) : t.startsNext}
          </p>
          {patients.length > 1 && (
            <label className="mt-4 flex items-center gap-2 text-sm text-paper/70">
              {t.showing}
              <select value={patient.id} onChange={(e) => onPick(Number(e.target.value))} className="min-h-11 rounded-[10px] bg-white/10 px-3 text-paper">
                {patients.map((p) => <option key={p.id} value={p.id} className="text-ink">{p.name}</option>)}
              </select>
            </label>
          )}
        </div>
      </section>

      <section aria-labelledby="week-h" className="rounded-[16px] border border-line bg-white p-5">
        <h2 id="week-h" className="font-display text-lg font-semibold">{t.week}</h2>
        <ol className="stagger mt-4 grid grid-cols-7 gap-1.5 text-center">
          {data.week.map((d) => (
            <li key={d.date} className={`rounded-xl px-1 py-2 ${d.date === today ? "bg-primary-soft" : ""}`}>
              <span className="block text-[13px] font-medium text-muted">{day(d.date, locale)}</span>
              <span className="mt-2 flex min-h-8 flex-col items-center gap-1.5">
                {d.doses.map((dose) => {
                  const st = DOSE[dose.status];
                  const label = t.dose[st.label];
                  return (
                    <span key={dose.id} title={`${dose.at.slice(11, 16)}: ${label}`} className={`grid size-7 place-items-center rounded-full ${st.cls}`}>
                      {st.Icon && <st.Icon className="size-3.5" aria-hidden />}
                      <span className="sr-only">{dose.at.slice(11, 16)} {label}</span>
                    </span>
                  );
                })}
              </span>
            </li>
          ))}
        </ol>
        <ul className="mt-4 flex flex-wrap gap-x-4 gap-y-1.5 text-[13px] text-muted" aria-label={t.legend}>
          {(["taken", "missed", "sent", "failed", "upcoming"] as DoseStatus[]).map((k) => (
            <li key={k} className="flex items-center gap-1.5">
              <span className={`size-3.5 rounded-full ${DOSE[k].cls}`} aria-hidden /> {t.dose[DOSE[k].label]}
            </li>
          ))}
        </ul>
      </section>

      <div className="grid gap-x-12 gap-y-10 md:grid-cols-2">
        <section aria-labelledby="sum-h" className="reveal border-t border-line pt-5">
          <div className="flex items-center gap-2">
            <h2 id="sum-h" className="font-display text-lg font-semibold">{t.summary}</h2>
            <span className="rounded bg-ink px-1 font-mono text-[10px] text-paper">AI</span>
          </div>
          {data.summary ? (
            <>
              <div className="mt-3 rounded-xl bg-line/50 p-2"><SmsBubble text={data.summary.text} /></div>
              <p className="mt-1 text-[13px] text-muted">{t.sentBySms} {when(data.summary.at, locale)}</p>
            </>
          ) : (
            <p className="mt-3 text-muted">{t.summaryFriday}</p>
          )}
          <button onClick={onSummary} disabled={sending} className="mt-4 inline-flex min-h-11 items-center gap-1.5 rounded-[10px] border border-line px-4 text-sm hover:border-primary disabled:opacity-50">
            <Send className="size-4" aria-hidden /> {sending ? dict.common.sending : t.sendNow}
          </button>
        </section>

        <section aria-labelledby="alerts-h" className="reveal border-t border-line pt-5">
          <h2 id="alerts-h" className="font-display text-lg font-semibold">{t.alerts}</h2>
          {data.alerts.length ? (
            <ul className="stagger mt-3 grid gap-3">
              {data.alerts.filter((a, i, all) => all.findIndex((b) => b.text === a.text) === i).slice(0, 4).map((a) => (
                <li key={a.at + a.text} className="grid gap-1">
                  <span className="flex items-center gap-2">
                    <VerdictBadge verdict={a.level} size="sm" label={a.level === "RED" ? t.goHospital : t.checkIn} />
                    <span className="text-[13px] text-muted">{when(a.at, locale)}</span>
                  </span>
                  <p className="text-sm">{a.text}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-muted">{t.noAlerts(patient.name)}</p>
          )}
        </section>

        <section aria-labelledby="ci-h" className="reveal border-t border-line pt-5">
          <h2 id="ci-h" className="font-display text-lg font-semibold">{t.recentCheckins}</h2>
          {data.checkins.length ? (
            <ul className="stagger mt-3 divide-y divide-line">
              {data.checkins.slice(0, 6).map((c) => (
                <li key={c.at + c.answer} className="flex items-baseline justify-between gap-3 py-2">
                  <span>{dict.checkin[c.category] ?? c.category}</span>
                  <span className="shrink-0 text-[13px] text-muted">{when(c.at, locale)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-muted">{t.noReplies}</p>
          )}
        </section>

        <section aria-labelledby="rd-h" className="reveal border-t border-line pt-5">
          <h2 id="rd-h" className="font-display text-lg font-semibold">{t.readings}</h2>
          {data.readings.length ? (
            <ul className="stagger mt-3 grid gap-2">
              {data.readings.slice(0, 4).map((r) => (
                <li key={r.at} className="flex items-center justify-between gap-2">
                  <span className="font-mono text-sm">{r.kind === "bp" ? `BP ${r.value1}/${r.value2}` : r.kind === "spo2" ? `${dict.reading.oxygen} ${r.value1}%` : r.kind === "temp" ? `${dict.reading.temp} ${r.value1}°F` : `${dict.reading.sugar} ${r.value1} mmol/L`}</span>
                  <span className="flex items-center gap-2">
                    {r.verdict !== "GREEN" && <VerdictBadge verdict={r.verdict} size="sm" label={r.verdict === "RED" ? dict.common.danger : dict.common.high} />}
                    <span className="text-[13px] text-muted">{when(r.at, locale)}</span>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-sm text-muted">{t.ussdHint(patient.name)}</p>
          )}
          <h3 className="mt-5 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">{t.medicines}</h3>
          <ul className="mt-2 grid gap-1 font-mono text-[13px]">
            {data.medicines.map((m) => <li key={m}>{m}</li>)}
            {!data.medicines.length && <li className="font-sans text-sm text-muted">{t.waitingDispense}</li>}
          </ul>
        </section>
      </div>
    </div>
  );
}
