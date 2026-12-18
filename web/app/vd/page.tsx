"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ArrowLeft, BookOpen, HeartPulse, PackageCheck, KeyRound, MessageSquareReply, Phone, Plus, Send, Siren, Stethoscope } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { SignIn, useMe } from "@/components/SignIn";
import { useStatus } from "@/lib/status";
import { SmsBubble } from "@/components/SmsBubble";
import { VerdictBadge } from "@/components/VerdictBadge";
import { BUTTON, CardSkeleton, Loading } from "@/components/ui";
import { api, post, type VdCase, type VdMe } from "@/lib/api";

const STATUS: Record<string, string> = {
  clarifying: "Ashwas needs one more detail",
  amber_pending: "An MBBS doctor is reviewing",
  green: "Final: plan matches the guideline",
  approved: "Final: approved by an MBBS doctor",
  red: "Refer now",
  closed: "Closed without an answer",
};
const NEEDS = {
  answer: { label: "Answer Ashwas", Icon: MessageSquareReply },
  doctor_question: { label: "The doctor asked you", Icon: Stethoscope },
  pay: { label: "Review fee waiting", Icon: KeyRound },
  dispense: { label: "Confirm the medicines you gave", Icon: PackageCheck },
  kemon_achen: { label: "Start Kemon Achen?", Icon: HeartPulse },
};
const EXAMPLE = "meye 3 bochor 12kg jor 3 din 102, khashi, nishshash 48. dibo zimax syp + napa";
const SPRING = { type: "spring", stiffness: 170, damping: 26 } as const;

const msg = (e: unknown) => String(e).replace(/^Error: \d+: /, "").replace(/^\{"detail":"(.*)"\}$/, "$1");
const time = (iso: string) => new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
const day = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short" });

function patientLine(c: VdCase) {
  const p = c.patient;
  const age = p.age_years != null ? `${p.age_years} y` : p.age_months != null ? `${p.age_months} mo` : null;
  const child = p.age_months != null || (p.age_years != null && p.age_years < 15);
  return [age, p.sex === "M" ? (child ? "boy" : "man") : p.sex === "F" ? (child ? "girl" : "woman") : null, p.weight_kg != null ? `${p.weight_kg} kg` : null, ...c.symptoms.slice(0, 3).map((x) => x.replace(/_/g, " "))]
    .filter(Boolean).join(" · ") || "New case";
}

export default function VillageDoctorPage() {
  const { me, refresh, signOut } = useMe();
  const [profile, setProfile] = useState<VdMe | null>(null);
  const [cases, setCases] = useState<VdCase[] | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState("");
  const village = me?.role === "village";

  const load = useCallback(async () => {
    try {
      const [p, cs] = await Promise.all([api<VdMe>("/vd/me"), api<VdCase[]>("/vd/cases")]);
      setProfile(p);
      setCases(cs);
      setError("");
    } catch (e) {
      setError(msg(e));
    }
  }, []);

  useEffect(() => {
    if (!village) return;
    const first = setTimeout(load);
    const t = setInterval(load, 4000); // MBBS doctors answer from their dashboard; this picks it up
    return () => {
      clearTimeout(first);
      clearInterval(t);
    };
  }, [load, village]);

  if (me === null) {
    return (
      <>
        <AppHeader />
        <SignIn
          demo="sign in as the demo village doctor with 01710000001. The code fills in by itself."
          village
          allowSignup
          title="Ashwas Check"
          intro="For village doctors with a smartphone. Send a case, get the verdict and talk to the MBBS doctor here. On a button phone, the same works by SMS."
          onDone={refresh}
        />
      </>
    );
  }
  if (me && !village) {
    return (
      <>
        <AppHeader />
        <main id="main" className="mx-auto w-full max-w-md flex-1 px-5 py-16">
          <h1 className="font-display text-[32px] font-bold tracking-tight">Ashwas Check</h1>
          <p className="mt-3 text-muted">This page is for village doctors. You are signed in with another kind of account.</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href={me.role === "family" ? "/family" : me.role === "patient" ? "/patient" : "/doctor"} className={BUTTON.primary}>Go to your page</Link>
            <button onClick={signOut} className={BUTTON.quiet}>Sign out</button>
          </div>
        </main>
      </>
    );
  }

  const current = cases?.find((c) => c.id === open) ?? null;
  return (
    <>
      <AppHeader />
      <main id="main" className="mx-auto w-full max-w-[1100px] flex-1 px-4 py-6 sm:px-5 sm:py-8">
        {error && <p role="alert" className="mb-4 text-sm text-verdict-red-strong">Cannot reach Ashwas: {error}</p>}
        {!profile || !cases ? (
          <Loading label="Loading your cases">
            <div className="h-40 animate-pulse rounded-[20px] bg-ink/90" />
            <CardSkeleton lines={3} className="p-5" />
          </Loading>
        ) : (
          <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,400px)_minmax(0,1fr)]">
            <div className={`grid min-w-0 grid-cols-[minmax(0,1fr)] gap-5 ${current ? "hidden lg:grid" : ""}`}>
              <Hero profile={profile} onSignOut={signOut} />
              <NewCase onSent={(c) => { setCases((cs) => [c, ...(cs ?? []).filter((x) => x.id !== c.id)]); setOpen(c.id); load(); }} />
              <CaseList cases={cases} open={open} onOpen={setOpen} />
              <Learning profile={profile} />
            </div>
            <div className={current ? "" : "hidden lg:block"}>
              {current ? (
                <CaseThread key={current.id} c={current} onBack={() => setOpen(null)} onChanged={(c) => { setCases((cs) => cs?.map((x) => (x.id === c.id ? c : x)) ?? null); load(); }} />
              ) : (
                <EmptyThread />
              )}
            </div>
          </div>
        )}
      </main>
    </>
  );
}

function Hero({ profile, onSignOut }: { profile: VdMe; onSignOut: () => void }) {
  const n = profile.cases;
  return (
    <section className="relative overflow-hidden rounded-[20px] bg-ink px-5 py-6 text-paper">
      <div className="dither-dark pointer-events-none absolute inset-0 opacity-60" aria-hidden />
      <div className="relative">
        <div className="flex items-start justify-between gap-3">
          <p className="text-[13px] font-semibold uppercase tracking-[0.16em] text-accent">Ashwas Check · {profile.code}</p>
          <button onClick={onSignOut} className="-mr-2 -mt-2 min-h-11 rounded-[10px] px-2 text-sm text-paper/70 hover:text-paper">Sign out</button>
        </div>
        <h1 className="mt-1 font-display text-[30px] font-bold leading-tight tracking-tight">
          Shagotom, <em className="font-serif font-normal">{profile.name}.</em>
        </h1>
        <p className="mt-1 text-paper/70">{[profile.union, profile.upazila].filter(Boolean).join(", ") || "Place not set: text REG with your union"}</p>
        <dl className="mt-5 grid grid-cols-3 gap-2 font-mono text-[13px]">
          {(["GREEN", "AMBER", "RED"] as const).map((v) => (
            <div key={v} className="rounded-xl bg-white/[0.07] px-3 py-2">
              <dt className="text-paper/60">{v}</dt>
              <dd className="text-xl text-paper">{n[v] ?? 0}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}

function NewCase({ onSent }: { onSent: (c: VdCase) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [waiting, setWaiting] = useState(false); // an earlier case still has an unanswered question

  async function send(closeOpen = false) {
    setBusy(true);
    setError("");
    try {
      const c = await post<VdCase>("/vd/cases", { text, close_open: closeOpen });
      setText("");
      setWaiting(false);
      onSent(c);
    } catch (e) {
      const m = msg(e);
      setWaiting(m.includes("waiting for your answer"));
      setError(m);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="new-h" className="rounded-[16px] border border-line bg-white p-5">
      <h2 id="new-h" className="flex items-center gap-2 font-display text-lg font-semibold"><Plus className="size-4 text-primary" aria-hidden /> New case</h2>
      <p className="mt-1 text-sm text-muted">Write it the way you would text it: age, weight, what is wrong, and the medicine you plan to give.</p>
      <form className="mt-3 grid gap-3" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <label htmlFor="case-text" className="sr-only">Case and your plan</label>
        <textarea
          id="case-text"
          required
          minLength={2}
          maxLength={480}
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={EXAMPLE}
          className="w-full resize-y rounded-[12px] border border-line bg-paper px-3 py-2.5 font-mono text-[14px] leading-relaxed focus:border-primary"
        />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <button type="button" onClick={() => setText(EXAMPLE)} className="min-h-11 rounded-[10px] px-1 text-sm text-primary underline underline-offset-2">Use an example</button>
          <button disabled={busy || text.trim().length < 2} className={`${BUTTON.primary} gap-1.5`}>
            <Send className="size-4" aria-hidden /> {busy ? "Checking…" : "Check this plan"}
          </button>
        </div>
      </form>
      {error && (
        <div role="alert" className="mt-3 rounded-[10px] bg-verdict-amber/10 px-3 py-2 text-sm">
          {error}
          {waiting && <button onClick={() => send(true)} disabled={busy} className="ml-1 font-medium text-primary underline underline-offset-2">Close it and send this as a new case</button>}
        </div>
      )}
    </section>
  );
}

function CaseList({ cases, open, onOpen }: { cases: VdCase[]; open: number | null; onOpen: (id: number) => void }) {
  const still = useReducedMotion();
  if (!cases.length) return <p className="rounded-[16px] border border-dashed border-line px-5 py-6 text-center text-sm text-muted">Your cases will appear here, with every reply from Ashwas and the doctor.</p>;
  return (
    <section aria-labelledby="cases-h">
      <h2 id="cases-h" className="mb-2 px-1 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">Your cases</h2>
      <ul className="grid grid-cols-[minmax(0,1fr)] gap-2">
        <AnimatePresence initial={false}>
          {cases.map((c) => {
            const need = c.needs && NEEDS[c.needs];
            return (
              <motion.li key={c.id} layout={!still} initial={still ? false : { opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} transition={SPRING}>
                <button
                  onClick={() => onOpen(c.id)}
                  aria-current={open === c.id ? "true" : undefined}
                  className={`w-full rounded-[14px] border bg-white px-4 py-3 text-left transition-colors hover:border-primary aria-[current=true]:border-primary aria-[current=true]:bg-primary-soft/40 ${c.verdict === "RED" ? "red-alert border-verdict-red/60" : need ? "border-verdict-amber/70" : "border-line"}`}
                >
                  <span className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
                    <span className="code text-[13px] text-muted">{c.code} · {day(c.created_at)}</span>
                    {c.verdict && <VerdictBadge verdict={c.verdict} size="sm" label={c.verdict === "AMBER" && c.status === "approved" ? "Approved" : undefined} />}
                  </span>
                  <span className="mt-1 block truncate font-medium">{patientLine(c)}</span>
                  {need ? (
                    <span className="mt-1.5 inline-flex items-center gap-1.5 text-sm font-medium text-ink"><need.Icon className="size-4 text-verdict-amber" aria-hidden /> {need.label}</span>
                  ) : (
                    <span className="mt-1 block text-sm text-muted">{STATUS[c.status] ?? c.status}</span>
                  )}
                </button>
              </motion.li>
            );
          })}
        </AnimatePresence>
      </ul>
    </section>
  );
}

function CaseThread({ c, onBack, onChanged }: { c: VdCase; onBack: () => void; onChanged: (c: VdCase) => void }) {
  const still = useReducedMotion();
  const { status } = useStatus();
  const end = useRef<HTMLLIElement>(null);
  const count = c.messages.length;
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "nearest" }); // braces: newer browsers return a Promise here, which React would call as a cleanup
  }, [count, still]);

  return (
    <section aria-labelledby="thread-h" className={`overflow-hidden rounded-[20px] border bg-white ${c.verdict === "RED" ? "red-alert border-verdict-red/60" : "border-line"}`}>
      <header className="flex items-center gap-3 border-b border-line px-4 py-3">
        <button onClick={onBack} className="grid size-11 shrink-0 place-items-center rounded-[10px] hover:bg-primary-soft lg:hidden" aria-label="Back to your cases"><ArrowLeft className="size-5" aria-hidden /></button>
        <div className="min-w-0 flex-1">
          <h2 id="thread-h" className="truncate font-display text-lg font-semibold">{patientLine(c)}</h2>
          <p className="code text-[13px] text-muted">Case {c.code} · {STATUS[c.status] ?? c.status}</p>
        </div>
        {c.verdict && <span className="hidden sm:block"><VerdictBadge verdict={c.verdict} size="sm" /></span>}
      </header>

      {c.verdict === "RED" && (
        <a href="tel:999" className="flex items-center justify-center gap-2 bg-verdict-red-strong px-4 py-2.5 font-medium text-paper">
          <Siren className="size-4" aria-hidden /> Refer now · Ambulance 999 <Phone className="size-4" aria-hidden />
        </a>
      )}

      <ol className="grid max-h-[min(60vh,560px)] gap-2 overflow-y-auto bg-paper/60 px-3 py-4 sm:px-5" aria-label="Messages in this case">
        <AnimatePresence initial={false}>
          {c.messages.map((m) => (
            <motion.li key={m.id} initial={still ? false : { opacity: 0, y: 10, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={SPRING}>
              <span className={`mb-0.5 block px-1 text-[11px] text-muted ${m.direction === "in" ? "text-right" : ""}`}>{m.direction === "in" ? "You" : "Ashwas"}</span>
              <SmsBubble text={m.text} out={m.direction === "in"} time={time(m.at)} />
            </motion.li>
          ))}
        </AnimatePresence>
        <li ref={end} aria-hidden />
      </ol>

      <div className="border-t border-line p-4 sm:px-5">
        <Action c={c} onChanged={onChanged} />
        <p className="mt-3 text-[12px] text-muted">{status?.applink === "mock" ? "Sandbox replies stay in the simulator. No SMS is sent." : "This thread shows replies even if SMS delivery fails."} Ashwas checks plans against the rules; doctors approve anything unsure. The AI never decides a dose.</p>
      </div>
    </section>
  );
}

/** The one thing this case is waiting for, if anything. */
function Action({ c, onChanged }: { c: VdCase; onChanged: (c: VdCase) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run(path: string, body: object, done?: () => void) {
    setBusy(true);
    setError("");
    try {
      onChanged(await post<VdCase>(`/vd/cases/${c.id}/${path}`, body));
      done?.();
    } catch (e) {
      setError(msg(e));
    } finally {
      setBusy(false);
    }
  }
  const err = error && <p role="alert" className="mt-2 text-sm text-verdict-red-strong">{error}</p>;

  if (c.needs === "answer" || c.needs === "doctor_question") {
    return <><Reply doctor={c.needs === "doctor_question"} busy={busy} onSend={(text, done) => run("reply", { text }, done)} />{err}</>;
  }
  if (c.needs === "pay") return <><Pay c={c} busy={busy} onPay={(otp) => run("pay", { otp })} />{err}</>;
  if (c.needs === "dispense") return <><Dispense c={c} busy={busy} onDone={(given) => run("dispense", { given })} />{err}</>;
  if (c.needs === "kemon_achen") return <><Enrol busy={busy} onEnrol={(b) => run("kemon-achen", b)} />{err}</>;
  if (c.status === "amber_pending") return <p className="flex items-start gap-2 text-sm"><Stethoscope className="mt-0.5 size-4 shrink-0 text-verdict-amber" aria-hidden /> An MBBS doctor is reviewing. Check this conversation for the answer.</p>;
  if (c.kemon_achen) {
    return (
      <p className="flex items-start gap-2 text-sm">
        <HeartPulse className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
        {c.kemon_achen === "running"
          ? "Kemon Achen is running: daily reminders to the patient, alerts to you and the family."
          : "Waiting for the patient to reply with the OTP sent to their phone. Reminders start once they agree."}
      </p>
    );
  }
  return null;
}

function Reply({ doctor, busy, onSend }: { doctor: boolean; busy: boolean; onSend: (text: string, done: () => void) => void }) {
  const [text, setText] = useState("");
  return (
    <form className="grid grid-cols-[minmax(0,1fr)] gap-2" onSubmit={(e) => { e.preventDefault(); onSend(text, () => setText("")); }}>
      <label htmlFor="reply" className="text-sm font-medium">{doctor ? "Answer the MBBS doctor's question" : "Answer Ashwas's question"}</label>
      <div className="flex gap-2">
        <input id="reply" required minLength={2} maxLength={480} value={text} onChange={(e) => setText(e.target.value)} placeholder={doctor ? "na, buke tana nai" : "14 kg"} className="min-h-11 min-w-0 flex-1 rounded-[10px] border border-line bg-paper px-3 font-mono text-[14px] focus:border-primary" />
        <button disabled={busy || text.trim().length < 2} className={`${BUTTON.primary} gap-1.5`}><Send className="size-4" aria-hidden /> Send</button>
      </div>
    </form>
  );
}

function Pay({ c, busy, onPay }: { c: VdCase; busy: boolean; onPay: (otp: string) => void }) {
  const [otp, setOtp] = useState(c.sandbox_otp ?? "");
  return (
    <form className="grid grid-cols-[minmax(0,1fr)] gap-2" onSubmit={(e) => { e.preventDefault(); onPay(otp); }}>
      <label htmlFor="otp" className="text-sm font-medium">Doctor review fee: enter the OTP Applink sent you</label>
      {c.sandbox_otp && <p className="rounded-[10px] bg-primary-soft px-3 py-2 text-sm">Sandbox: no SMS is sent and nothing is charged, so the OTP is filled in for you.</p>}
      <div className="flex gap-2">
        <input id="otp" required inputMode="numeric" pattern="\d{4,8}" maxLength={8} value={otp} onChange={(e) => setOtp(e.target.value)} className="code min-h-11 w-36 rounded-[10px] border border-line bg-paper px-3 tracking-[0.3em] focus:border-primary" />
        <button disabled={busy} className={BUTTON.primary}>{busy ? "Checking…" : "Pay with Applink"}</button>
      </div>
    </form>
  );
}

function Dispense({ c, busy, onDone }: { c: VdCase; busy: boolean; onDone: (given: string[]) => void }) {
  const [given, setGiven] = useState(() => new Set(c.medicines.map((m) => m.name)));
  const toggle = (n: string) => setGiven((g) => { const next = new Set(g); if (next.has(n)) next.delete(n); else next.add(n); return next; });
  return (
    <form className="grid grid-cols-[minmax(0,1fr)] gap-3" onSubmit={(e) => { e.preventDefault(); onDone([...given]); }}>
      <p className="text-sm"><strong className="font-medium">Which medicines did you actually give?</strong> Reminders follow only what you tick.</p>
      <ul className="grid gap-2">
        {c.medicines.map((m) => (
          <li key={m.name}>
            <label className="flex min-h-11 items-center gap-3 rounded-[10px] border border-line bg-paper px-3 has-[:checked]:border-primary">
              <input type="checkbox" checked={given.has(m.name)} onChange={() => toggle(m.name)} className="size-4 accent-[var(--color-primary)]" />
              <span className="font-mono text-[13px]">{m.label}</span>
            </label>
          </li>
        ))}
      </ul>
      <button disabled={busy || !given.size} className={`${BUTTON.primary} justify-self-start gap-1.5`}><PackageCheck className="size-4" aria-hidden /> {busy ? "Saving…" : "Confirm"}</button>
    </form>
  );
}

function Enrol({ busy, onEnrol }: { busy: boolean; onEnrol: (b: { patient_phone: string; family_phone: string; patient_name: string }) => void }) {
  const [b, setB] = useState({ patient_phone: "", family_phone: "", patient_name: "" });
  const field = "mt-1 block min-h-11 w-full rounded-[10px] border border-line bg-paper px-3 focus:border-primary";
  const set = (k: keyof typeof b) => (e: React.ChangeEvent<HTMLInputElement>) => setB({ ...b, [k]: e.target.value });
  return (
    <form className="grid grid-cols-[minmax(0,1fr)] gap-3" onSubmit={(e) => { e.preventDefault(); onEnrol(b); }}>
      <p className="text-sm"><strong className="font-medium">Kemon Achen:</strong> daily medicine reminders for the patient, and an alert to the family if they miss doses or feel unwell. The patient agrees by OTP first.</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="text-sm font-medium">Patient name<input maxLength={60} value={b.patient_name} onChange={set("patient_name")} className={field} /></label>
        <label className="text-sm font-medium">Patient&apos;s number<input required type="tel" pattern="01[3-9]\d{8}" maxLength={11} value={b.patient_phone} onChange={set("patient_phone")} placeholder="01XXXXXXXXX" className={`${field} code`} /></label>
        <label className="text-sm font-medium">Family number<input required type="tel" pattern="01[3-9]\d{8}" maxLength={11} value={b.family_phone} onChange={set("family_phone")} placeholder="01XXXXXXXXX" className={`${field} code`} /></label>
      </div>
      <button disabled={busy} className={`${BUTTON.primary} justify-self-start gap-1.5`}><HeartPulse className="size-4" aria-hidden /> {busy ? "Starting…" : "Start Kemon Achen"}</button>
    </form>
  );
}

function Learning({ profile }: { profile: VdMe }) {
  return (
    <section aria-labelledby="learn-h" className="rounded-[16px] border border-line bg-white p-5">
      <h2 id="learn-h" className="flex items-center gap-2 font-display text-lg font-semibold"><BookOpen className="size-4 text-primary" aria-hidden /> What you have learned</h2>
      {profile.learning.length ? (
        <ul className="mt-3 grid gap-3">
          {profile.learning.map((t) => (
            <li key={t.topic} className="text-sm">
              <span className="font-medium">{t.title}</span>
              <span className="block text-muted">
                Corrected {t.mistakes}×. Right in {t.right_since_last} later case{t.right_since_last === 1 ? "" : "s"} since
                {t.repeated_after_lesson ? `, repeated ${t.repeated_after_lesson}× after the lesson` : ""}.
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-muted">No plan corrections yet. When a doctor corrects a plan, the lesson comes with the answer and shows up here.</p>
      )}
    </section>
  );
}

function EmptyThread() {
  return (
    <div className="grid min-h-[420px] place-items-center rounded-[20px] border border-dashed border-line px-8 text-center">
      <div className="max-w-sm">
        <MessageSquareReply className="mx-auto size-8 text-primary" aria-hidden />
        <p className="mt-3 font-display text-xl font-semibold">Reassurance, <em className="font-serif font-normal">in under a minute.</em></p>
        <p className="mt-2 text-sm text-muted">Send a case, or open one to see Ashwas&apos;s answer and talk to the MBBS doctor.</p>
      </div>
    </div>
  );
}
