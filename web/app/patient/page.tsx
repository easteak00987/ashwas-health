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
import { CHECKIN_LABEL } from "@/lib/format";
import { useStatus } from "@/lib/status";

type Dose = KaPatient["week"][number]["doses"][number];
type Menu = { name: string; question: string; options: string[] };

const time = (iso: string) => iso.slice(11, 16);
const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit" });
const reason = (e: unknown) => String(e).replace(/^Error: \d+: /, "");

export default function PatientPage() {
  const { me, refresh, signOut } = useMe();
  const { status } = useStatus();
  const [data, setData] = useState<KaPatient | null | undefined>(undefined);
  const [reply, setReply] = useState("");
  const [menu, setMenu] = useState<Menu | null>(null);
  const [error, setError] = useState("");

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
          intro="For patients on Kemon Achen: sign in with the number your village doctor enrolled. You can do everything here that you can do by replying to the SMS."
          demo={status?.env === "sandbox" ? "play scenario 5 on Try it first, then sign in as Rahima with 01710000002. The code fills in by itself." : undefined}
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
          <h1 className="font-display text-[32px] font-bold tracking-tight">My medicines</h1>
          <p className="mt-3 text-muted">This page is for patients on Kemon Achen. You are signed in with another kind of account.</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href={page} className={BUTTON.primary}>Go to your page</Link>
            <button onClick={signOut} className={BUTTON.quiet}>Sign out</button>
          </div>
        </main>
      </>
    );
  }

  async function act(path: string, body: unknown) {
    try {
      const r = await post<{ reply: string; question?: string | null }>(path, body);
      setReply(r.reply);
      setMenu(r.question ? { name: r.question, ...(await api<Omit<Menu, "name">>(`/patient/menu/${r.question}`)) } : null);
      await load();
    } catch (e) {
      setError(reason(e));
    }
  }

  return (
    <>
      <AppHeader />
      <main id="main" className="mx-auto w-full max-w-[880px] flex-1 px-5 py-8">
        <p className="mb-4 flex justify-end"><button onClick={signOut} className="-mr-3 min-h-11 rounded-[10px] px-3 text-sm text-muted hover:text-ink">Sign out</button></p>
        {error && <p role="alert" className="mb-4 text-sm text-verdict-red-strong">{error}</p>}
        {data === undefined ? (
          <Loading label="Loading your medicines">
            <div className="h-44 animate-pulse rounded-[20px] bg-ink/90" />
            <div className="grid gap-2 md:grid-cols-2"><CardSkeleton className="p-5" /><CardSkeleton className="p-5" /></div>
          </Loading>
        ) : data === null ? (
          <div className="mx-auto max-w-md py-16 text-center">
            <h1 className="font-display text-[32px] font-bold tracking-tight">Kemon Achen</h1>
            <p className="mt-3 text-muted">No Kemon Achen record for your number. It starts when your village doctor enrols you and you agree by SMS.</p>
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

  return (
    <div className="grid gap-6">
      <section className="relative overflow-hidden rounded-[20px] bg-ink px-6 py-7 text-paper">
        <div className="dither-dark pointer-events-none absolute inset-0 opacity-60" aria-hidden />
        <div className="relative">
          <p className="text-[13px] font-semibold uppercase tracking-[0.16em] text-accent">Kemon Achen · my medicines</p>
          <h1 className="mt-2 font-display text-[32px] font-bold tracking-tight">
            Kemon achen, <em className="font-serif font-normal">{patient.name}?</em>
          </h1>
          <p className="mt-3 text-lg text-paper/80">
            {!on ? "Kemon Achen is stopped. Your history stays here; your village doctor can start it again."
              : adherence.due ? <>You took <strong className="text-paper"><Odometer value={adherence.taken} /> of {adherence.due}</strong> reminded doses in the last 7 days.</>
              : "Reminders start at your next dose time."}
          </p>
        </div>
      </section>

      <AnimatePresence>
        {reply && (
          <motion.div key={reply} role="status" initial={still ? false : { opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}
            className="rounded-[16px] border border-line bg-white p-4">
            <p className="mb-2 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">Ashwas replied</p>
            <SmsBubble text={reply} />
          </motion.div>
        )}
      </AnimatePresence>

      <div className="grid gap-6 md:grid-cols-2">
        <section aria-labelledby="today-h" className="rounded-[16px] border border-line bg-white p-5">
          <h2 id="today-h" className="font-display text-lg font-semibold">Today&apos;s doses</h2>
          {today.length ? (
            <ul className="mt-3 divide-y divide-line">
              {today.map((d) => <DoseRow key={d.id} dose={d} disabled={!on} onTaken={() => act("/patient/checkin", { answer: "taken", schedule_id: d.id })} />)}
            </ul>
          ) : <p className="mt-3 text-muted">No doses today.</p>}
          <h3 className="mt-5 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">My medicines</h3>
          <ul className="mt-2 grid gap-1 font-mono text-[13px]">
            {data.medicines.map((m) => <li key={m}>{m}</li>)}
            {!data.medicines.length && <li className="font-sans text-sm text-muted">Waiting for your village doctor to confirm what was given.</li>}
          </ul>
        </section>

        <section aria-labelledby="feel-h" className="rounded-[16px] border border-line bg-white p-5">
          <h2 id="feel-h" className="font-display text-lg font-semibold">How are you today?</h2>
          {menu ? (
            <>
              <p className="mt-1 text-sm text-muted">{menu.question} You can also reply with the number by SMS.</p>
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
              <button disabled={!on} onClick={() => act("/patient/checkin", { answer: "fine" })} className={BUTTON.primary}>I feel fine</button>
              <button disabled={!on} onClick={() => act("/patient/checkin", { answer: "unwell" })} className={BUTTON.quiet}>I feel unwell</button>
            </div>
          )}
          <p className="mt-3 text-[13px] text-muted">Chest pain, breathlessness or fits: call 999 now. Your family and village doctor are told.</p>
        </section>

        <ReadingForm disabled={!on} act={act} />

        <section aria-labelledby="hist-h" className="rounded-[16px] border border-line bg-white p-5">
          <h2 id="hist-h" className="font-display text-lg font-semibold">Recent</h2>
          {data.readings.length + data.checkins.length ? (
            <ul className="mt-3 divide-y divide-line">
              {data.readings.slice(0, 3).map((r) => (
                <li key={"r" + r.at} className="flex items-center justify-between gap-2 py-2">
                  <span className="font-mono text-sm">{r.kind === "bp" ? `BP ${r.value1}/${r.value2}` : r.kind === "sugar" ? `Sugar ${r.value1}` : r.kind === "spo2" ? `Oxygen ${r.value1}%` : `Temp ${r.value1}°F`}</span>
                  <span className="flex items-center gap-2">
                    {r.verdict !== "GREEN" && <VerdictBadge verdict={r.verdict} size="sm" label={r.verdict === "RED" ? "Danger" : "High"} />}
                    <span className="text-[13px] text-muted">{when(r.at)}</span>
                  </span>
                </li>
              ))}
              {data.checkins.slice(0, 4).map((c) => (
                <li key={"c" + c.at + c.answer} className="flex items-baseline justify-between gap-3 py-2">
                  <span>{CHECKIN_LABEL[c.category] ?? c.category}</span>
                  <span className="shrink-0 text-[13px] text-muted">{when(c.at)}</span>
                </li>
              ))}
            </ul>
          ) : <p className="mt-3 text-muted">Nothing yet.</p>}
        </section>
      </div>

      {on && (
        <section aria-labelledby="stop-h" className="rounded-[16px] border border-line bg-white p-5">
          <h2 id="stop-h" className="font-display text-lg font-semibold">Stop Kemon Achen</h2>
          <p className="mt-1 text-sm text-muted">No more reminders, alerts or family summaries. Same as replying STOP to any Kemon Achen SMS.</p>
          <div className="mt-3">
            <ConfirmButton label="Stop my reminders" question="Stop all Kemon Achen SMS?" confirmLabel="Yes, stop" onConfirm={() => post(`/kemon/patients/${patient.id}/stop`).then(onStopped)} />
          </div>
        </section>
      )}
    </div>
  );
}

/** Mark taken: the button turns into progress, then the tick draws itself. */
function DoseRow({ dose, disabled, onTaken }: { dose: Dose; disabled: boolean; onTaken: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const due = dose.status === "sent" || dose.status === "missed";
  return (
    <li className="flex min-h-14 items-center justify-between gap-3 py-2">
      <span>
        <span className="font-mono text-sm">{time(dose.at)}</span>
        <span className="ml-3 text-sm text-muted">{dose.status === "taken" ? "Taken" : dose.status === "missed" ? "Not answered yet" : due ? "Reminder sent" : dose.status === "upcoming" || dose.status === "pending" ? "Later today" : "Not sent"}</span>
      </span>
      {dose.status === "taken" ? (
        <span className="grid size-9 place-items-center rounded-full bg-primary text-paper"><DrawnCheck /><span className="sr-only">Taken</span></span>
      ) : due ? (
        <button disabled={disabled || busy} aria-busy={busy} onClick={() => { setBusy(true); onTaken().finally(() => setBusy(false)); }} className={`${BUTTON.primary} min-w-32 justify-center`}>
          {busy ? <span className="size-4 animate-spin rounded-full border-2 border-paper/40 border-t-paper motion-reduce:animate-none" aria-label="Saving" /> : "Mark taken"}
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
  return (
    <section aria-labelledby="read-h" className="rounded-[16px] border border-line bg-white p-5">
      <h2 id="read-h" className="font-display text-lg font-semibold">Enter a reading</h2>
      <div role="radiogroup" aria-label="Reading" className="mt-3 inline-flex rounded-[10px] border border-line p-1 text-sm">
        {(["bp", "sugar"] as const).map((k) => (
          <button key={k} role="radio" aria-checked={kind === k} onClick={() => setKind(k)} className="min-h-9 rounded-lg px-4 aria-checked:bg-primary-soft aria-checked:font-medium">{k === "bp" ? "Blood pressure" : "Sugar"}</button>
        ))}
      </div>
      <form className="mt-3 flex flex-wrap items-end gap-3" onSubmit={(e) => {
        e.preventDefault();
        act("/patient/reading", kind === "bp" ? { kind, value1: Number(a), value2: Number(b) } : { kind, value1: Number(a) }).then(() => { setA(""); setB(""); });
      }}>
        <label className="w-28 text-sm font-medium">{kind === "bp" ? "Top number" : "mmol/L"}
          <input required inputMode="decimal" value={a} onChange={(e) => setA(e.target.value)} placeholder={kind === "bp" ? "140" : "7.5"} className={field} />
        </label>
        {kind === "bp" && (
          <label className="w-28 text-sm font-medium">Bottom number
            <input required inputMode="numeric" value={b} onChange={(e) => setB(e.target.value)} placeholder="90" className={field} />
          </label>
        )}
        <button disabled={disabled} className={BUTTON.primary}>Save</button>
      </form>
      <p className="mt-3 text-[13px] text-muted">Checked by the same rules as an SMS reading. High readings alert your village doctor.</p>
    </section>
  );
}
