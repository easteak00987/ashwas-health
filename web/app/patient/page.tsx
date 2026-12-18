"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { DrawnCheck, Odometer } from "@/components/Motion";
import { SignIn, useMe } from "@/components/SignIn";
import { SmsBubble } from "@/components/SmsBubble";
import { BUTTON, CardSkeleton, ConfirmButton, Loading } from "@/components/ui";
import { VerdictBadge } from "@/components/VerdictBadge";
import { api, post, type KaPatient, type KaPatientRow } from "@/lib/api";
import { asciiDigits, useLang, useT } from "@/lib/i18n";
import { useStatus } from "@/lib/status";

type Dose = KaPatient["week"][number]["doses"][number];
type Menu = { name: string; question: string; options: string[] };

const time = (iso: string) => iso.slice(11, 16);
const when = (iso: string, locale: string) => new Date(iso).toLocaleString(locale, { weekday: "short", hour: "2-digit", minute: "2-digit" });
const reason = (e: unknown) => String(e).replace(/^Error: \d+: /, "");

export default function PatientPage() {
  const { me, refresh, signOut } = useMe();
  const { status } = useStatus();
  const [data, setData] = useState<KaPatient | null | undefined>(undefined);
  const [reply, setReply] = useState("");
  const [menu, setMenu] = useState<Menu | null>(null);
  const [error, setError] = useState("");
  const dict = useT();
  const t = dict.patient;
  const lang = useLang();

  const load = useCallback(async () => {
    try {
      const [mine] = await api<KaPatientRow[]>("/kemon/patients");
      setData(mine ? await api<KaPatient>(`/kemon/patients/${mine.id}`) : null);
      setError("");
    } catch (e) {
      setError(reason(e));
    }
  }, []);

  useEffect(() => {
    if (me?.role !== "patient") return;
    const first = setTimeout(load);
    const t = setInterval(load, 5000); // a reply sent by SMS shows up here too
    return () => {
      clearTimeout(first);
      clearInterval(t);
    };
  }, [load, me]);

  if (me === undefined) return <><AppHeader /><main id="main" className="mx-auto max-w-[880px] px-5 py-8"><Loading><CardSkeleton /></Loading></main></>;

  if (me === null) {
    return (
      <>
        <AppHeader />
        <SignIn
          title="Kemon Achen"
          intro={t.intro}
          demo={status?.env === "sandbox" ? t.demo : undefined}
          onDone={refresh}
        />
      </>
    );
  }

  if (me.role !== "patient") {
    const page = { family: "/family", village: "/vd" }[me.role as string] ?? "/doctor";
    return (
      <>
        <AppHeader />
        <main id="main" className="mx-auto max-w-md px-5 py-16">
          <h1 className="font-display text-[32px] font-bold tracking-tight">{t.myMedicines}</h1>
          <p className="mt-3 text-muted">{t.otherAccount}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href={page} className={BUTTON.primary}>{dict.common.goToYourPage}</Link>
            <button onClick={signOut} className={BUTTON.quiet}>{dict.common.signOut}</button>
          </div>
        </main>
      </>
    );
  }

  async function act(path: string, body: unknown) {
    try {
      const r = await post<{ reply: string; question?: string | null }>(path, { ...(body as object), lang });
      setReply(r.reply);
      setMenu(r.question ? { name: r.question, ...(await api<Omit<Menu, "name">>(`/patient/menu/${r.question}?lang=${lang}`)) } : null);
      await load();
    } catch (e) {
      setError(reason(e));
    }
  }

  return (
    <>
      <AppHeader />
      <main id="main" className="mx-auto w-full max-w-[880px] flex-1 px-5 py-8">
        <p className="mb-4 flex justify-end"><button onClick={signOut} className="-mr-3 min-h-11 rounded-[10px] px-3 text-sm text-muted hover:text-ink">{dict.common.signOut}</button></p>
        {error && <p role="alert" className="mb-4 text-sm text-verdict-red-strong">{error}</p>}
        {data === undefined ? (
          <Loading label={t.loadingMeds}>
            <div className="h-44 shimmer rounded-[20px] bg-ink/90" />
            <div className="grid gap-2 md:grid-cols-2"><CardSkeleton className="p-5" /><CardSkeleton className="p-5" /></div>
          </Loading>
        ) : data === null ? (
          <div className="mx-auto max-w-md py-16 text-center">
            <h1 className="font-display text-[32px] font-bold tracking-tight">Kemon Achen</h1>
            <p className="mt-3 text-muted">{t.noRecord}</p>
          </div>
        ) : (
          <PatientView data={data} reply={reply} menu={menu} act={act} onStopped={load} />
        )}
      </main>
    </>
  );
}

function PatientView({ data, reply, menu, act, onStopped }: {
  data: KaPatient; reply: string; menu: Menu | null; act: (path: string, body: unknown) => Promise<void>; onStopped: () => void;
}) {
  const { patient, adherence } = data;
  const today = data.week.find((d) => d.date === data.now.slice(0, 10))?.doses ?? [];
  const on = patient.enrolled;
  const still = useReducedMotion();
  const dict = useT();
  const t = dict.patient;
  const locale = dict.common.locale;

  return (
    <div className="grid gap-6">
      <section className="relative overflow-hidden rounded-[20px] bg-ink px-6 py-7 text-paper">
        <div className="dither-dark pointer-events-none absolute inset-0 opacity-60" aria-hidden />
        <div className="relative">
          <p className="text-[13px] font-semibold uppercase tracking-[0.16em] text-accent">{t.eyebrow}</p>
          <h1 className="mt-2 font-display text-[32px] font-bold tracking-tight">
            {t.hello} <em className="font-serif font-normal">{patient.name}?</em>
          </h1>
          <p className="mt-3 text-lg text-paper/80">
            {!on ? t.stopped
              : adherence.due ? t.took(<Odometer value={adherence.taken} />, adherence.due)
              : t.startsNext}
          </p>
        </div>
      </section>

      <AnimatePresence>
        {reply && (
          <motion.div key={reply} role="status" initial={still ? false : { opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}
            className="rounded-[16px] border border-line bg-white p-4">
            <p className="mb-2 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">{t.replied}</p>
            <SmsBubble text={reply} />
          </motion.div>
        )}
      </AnimatePresence>

      <div className="grid gap-x-12 gap-y-10 md:grid-cols-2">
        <section aria-labelledby="today-h" className="reveal border-t border-line pt-5">
          <h2 id="today-h" className="font-display text-lg font-semibold">{t.today}</h2>
          {today.length ? (
            <ul className="stagger mt-3 divide-y divide-line">
              {today.map((d) => <DoseRow key={d.id} dose={d} t={t} disabled={!on} onTaken={() => act("/patient/checkin", { answer: "taken", schedule_id: d.id })} />)}
            </ul>
          ) : <p className="mt-3 text-muted">{t.noDoses}</p>}
          <h3 className="mt-5 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">{t.myMedicines}</h3>
          <ul className="mt-2 grid gap-1 font-mono text-[13px]">
            {data.medicines.map((m) => <li key={m}>{m}</li>)}
            {!data.medicines.length && <li className="font-sans text-sm text-muted">{t.waitingDispense}</li>}
          </ul>
        </section>

        <section aria-labelledby="feel-h" className="reveal border-t border-line pt-5">
          <h2 id="feel-h" className="font-display text-lg font-semibold">{t.howToday}</h2>
          {menu ? (
            <>
              <p className="mt-1 text-sm text-muted">{menu.question} {t.alsoSms}</p>
              <div className="mt-3 grid gap-2">
                {menu.options.map((o, i) => (
                  <button key={o} onClick={() => act("/patient/checkin", { answer: String(i + 1) })} className={`${BUTTON.quiet} justify-start text-left`}>
                    <span className="mr-2 font-mono text-muted">{i + 1}</span>{o}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <div className="mt-3 flex flex-wrap gap-2">
              <button disabled={!on} onClick={() => act("/patient/checkin", { answer: "fine" })} className={BUTTON.primary}>{t.fine}</button>
              <button disabled={!on} onClick={() => act("/patient/checkin", { answer: "unwell" })} className={BUTTON.quiet}>{t.unwell}</button>
            </div>
          )}
          <p className="mt-3 text-[13px] text-muted">{t.emergency}</p>
        </section>

        <ReadingForm disabled={!on} act={act} />

        <section aria-labelledby="hist-h" className="reveal border-t border-line pt-5">
          <h2 id="hist-h" className="font-display text-lg font-semibold">{t.recent}</h2>
          {data.readings.length + data.checkins.length ? (
            <ul className="stagger mt-3 divide-y divide-line">
              {data.readings.slice(0, 3).map((r) => (
                <li key={"r" + r.at} className="flex items-center justify-between gap-2 py-2">
                  <span className="font-mono text-sm">{r.kind === "bp" ? `BP ${r.value1}/${r.value2}` : r.kind === "sugar" ? `${dict.reading.sugar} ${r.value1}` : r.kind === "spo2" ? `${dict.reading.oxygen} ${r.value1}%` : `${dict.reading.temp} ${r.value1}°F`}</span>
                  <span className="flex items-center gap-2">
                    {r.verdict !== "GREEN" && <VerdictBadge verdict={r.verdict} size="sm" label={r.verdict === "RED" ? dict.common.danger : dict.common.high} />}
                    <span className="text-[13px] text-muted">{when(r.at, locale)}</span>
                  </span>
                </li>
              ))}
              {data.checkins.slice(0, 4).map((c) => (
                <li key={"c" + c.at + c.answer} className="flex items-baseline justify-between gap-3 py-2">
                  <span>{dict.checkin[c.category] ?? c.category}</span>
                  <span className="shrink-0 text-[13px] text-muted">{when(c.at, locale)}</span>
                </li>
              ))}
            </ul>
          ) : <p className="mt-3 text-muted">{t.nothing}</p>}
        </section>
      </div>

      {on && (
        <section aria-labelledby="stop-h" className="reveal border-t border-line pt-5">
          <h2 id="stop-h" className="font-display text-lg font-semibold">{t.stopTitle}</h2>
          <p className="mt-1 text-sm text-muted">{t.stopText}</p>
          <div className="mt-3">
            <ConfirmButton label={t.stopButton} question={t.stopQ} confirmLabel={t.stopYes} onConfirm={() => post(`/kemon/patients/${patient.id}/stop`).then(onStopped)} />
          </div>
        </section>
      )}
    </div>
  );
}

/** Mark taken: the button turns into progress, then the tick draws itself. */
function DoseRow({ dose, t, disabled, onTaken }: { dose: Dose; t: ReturnType<typeof useT>["patient"]; disabled: boolean; onTaken: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const due = dose.status === "sent" || dose.status === "missed";
  return (
    <li className="flex min-h-14 items-center justify-between gap-3 py-2">
      <span>
        <span className="font-mono text-sm">{time(dose.at)}</span>
        <span className="ml-3 text-sm text-muted">{dose.status === "taken" ? t.dose.taken : dose.status === "missed" ? t.dose.missed : due ? t.dose.sent : dose.status === "upcoming" || dose.status === "pending" ? t.dose.later : t.dose.notSent}</span>
      </span>
      {dose.status === "taken" ? (
        <span className="grid size-9 place-items-center rounded-full bg-primary text-paper"><DrawnCheck /><span className="sr-only">{t.dose.taken}</span></span>
      ) : due ? (
        <button disabled={disabled || busy} aria-busy={busy} onClick={() => { setBusy(true); onTaken().finally(() => setBusy(false)); }} className={`${BUTTON.primary} min-w-32 justify-center`}>
          {busy ? <span className="size-4 animate-spin rounded-full border-2 border-paper/40 border-t-paper motion-reduce:animate-none" aria-label={t.dose.taken} /> : t.markTaken}
        </button>
      ) : null}
    </li>
  );
}

function ReadingForm({ disabled, act }: { disabled: boolean; act: (path: string, body: unknown) => Promise<void> }) {
  const [kind, setKind] = useState<"bp" | "sugar">("bp");
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const field = "mt-1 block min-h-11 w-full rounded-[10px] border border-line bg-white px-3 font-mono";
  const dict = useT();
  const t = dict.patient;
  return (
    <section aria-labelledby="read-h" className="reveal border-t border-line pt-5">
      <h2 id="read-h" className="font-display text-lg font-semibold">{t.enterReading}</h2>
      <div role="radiogroup" aria-label={t.enterReading} className="mt-3 inline-flex rounded-[10px] border border-line p-1 text-sm">
        {(["bp", "sugar"] as const).map((k) => (
          <button key={k} role="radio" aria-checked={kind === k} onClick={() => setKind(k)} className="min-h-9 rounded-lg px-4 aria-checked:bg-primary-soft aria-checked:font-medium">{k === "bp" ? t.bp : dict.reading.sugar}</button>
        ))}
      </div>
      <form className="mt-3 flex flex-wrap items-end gap-3" onSubmit={(e) => {
        e.preventDefault();
        act("/patient/reading", kind === "bp" ? { kind, value1: Number(a), value2: Number(b) } : { kind, value1: Number(a) }).then(() => { setA(""); setB(""); });
      }}>
        <label className="w-28 text-sm font-medium">{kind === "bp" ? t.top : "mmol/L"}
          <input required inputMode="decimal" value={a} onChange={(e) => setA(asciiDigits(e.target.value))} placeholder={kind === "bp" ? "140" : "7.5"} className={field} />
        </label>
        {kind === "bp" && (
          <label className="w-28 text-sm font-medium">{t.bottom}
            <input required inputMode="numeric" value={b} onChange={(e) => setB(asciiDigits(e.target.value))} placeholder="90" className={field} />
          </label>
        )}
        <button disabled={disabled} className={BUTTON.primary}>{dict.common.save}</button>
      </form>
      <p className="mt-3 text-[13px] text-muted">{t.readingNote}</p>
    </section>
  );
}
