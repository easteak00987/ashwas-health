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
import { asciiDigits, useT } from "@/lib/i18n";
import type { Dict } from "@/lib/dict";

const NEEDS = {
  answer: MessageSquareReply,
  doctor_question: Stethoscope,
  pay: KeyRound,
  dispense: PackageCheck,
  kemon_achen: HeartPulse,
};
const EXAMPLE = "meye 3 bochor 12kg jor 3 din 102, khashi, nishshash 48. dibo zimax syp + napa";
const SPRING = { type: "spring", stiffness: 170, damping: 26 } as const;

const msg = (e: unknown) => String(e).replace(/^Error: \d+: /, "").replace(/^\{"detail":"(.*)"\}$/, "$1");
const time = (iso: string) => new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
const day = (iso: string, locale: string) => new Date(iso).toLocaleDateString(locale, { day: "numeric", month: "short" });

function patientLine(c: VdCase, w: Dict["vd"]["who"]) {
  const p = c.patient;
  const age = p.age_years != null ? `${p.age_years} y` : p.age_months != null ? `${p.age_months} mo` : null;
  const child = p.age_months != null || (p.age_years != null && p.age_years < 15);
  return [age, p.sex === "M" ? (child ? w.boy : w.man) : p.sex === "F" ? (child ? w.girl : w.woman) : null, p.weight_kg != null ? `${p.weight_kg} kg` : null, ...c.symptoms.slice(0, 3).map((x) => x.replace(/_/g, " "))]
    .filter(Boolean).join(" · ") || w.newCase;
}

export default function VillageDoctorPage() {
  const { me, refresh, signOut } = useMe();
  const [profile, setProfile] = useState<VdMe | null>(null);
  const [cases, setCases] = useState<VdCase[] | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState("");
  const village = me?.role === "village";
  const dict = useT();
  const t = dict.vd;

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
          demo={t.demo}
          village
          allowSignup
          title="Ashwas Check"
          intro={t.intro}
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
          <p className="mt-3 text-muted">{t.otherAccount}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href={me.role === "family" ? "/family" : me.role === "patient" ? "/patient" : "/doctor"} className={BUTTON.primary}>{dict.common.goToYourPage}</Link>
            <button onClick={signOut} className={BUTTON.quiet}>{dict.common.signOut}</button>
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
        {error && <p role="alert" className="mb-4 text-sm text-verdict-red-strong">{dict.family.unreachable} {error}</p>}
        {!profile || !cases ? (
          <Loading label={t.loading}>
            <div className="h-40 shimmer rounded-[20px] bg-ink/90" />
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
  const dict = useT();
  const t = dict.vd;
  return (
    <section className="relative overflow-hidden rounded-[20px] bg-ink px-5 py-6 text-paper">
      <div className="dither-dark pointer-events-none absolute inset-0 opacity-60" aria-hidden />
      <div className="relative">
        <div className="flex items-start justify-between gap-3">
          <p className="text-[13px] font-semibold uppercase tracking-[0.16em] text-accent">Ashwas Check · {profile.code}</p>
          <button onClick={onSignOut} className="-mr-2 -mt-2 min-h-11 rounded-[10px] px-2 text-sm text-paper/70 hover:text-paper">{dict.common.signOut}</button>
        </div>
        <h1 className="mt-1 font-display text-[30px] font-bold leading-tight tracking-tight">
          {t.hello} <em className="font-serif font-normal">{profile.name}.</em>
        </h1>
        <p className="mt-1 text-paper/70">{[profile.union, profile.upazila].filter(Boolean).join(", ") || t.noPlace}</p>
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
  const dict = useT();
  const t = dict.vd;
  const mock = useStatus().status?.applink === "mock";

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
      <h2 id="new-h" className="flex items-center gap-2 font-display text-lg font-semibold"><Plus className="size-4 text-primary" aria-hidden /> {t.newCase}</h2>
      <p className="mt-1 text-sm text-muted">{t.newCaseHint}</p>
      <form className="mt-3 grid gap-3" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <label htmlFor="case-text" className="sr-only">{t.caseLabel}</label>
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
          {mock && <button type="button" onClick={() => setText(EXAMPLE)} className="min-h-11 rounded-[10px] px-1 text-sm text-primary underline underline-offset-2">{t.useExample}</button>}
          <button disabled={busy || text.trim().length < 2} className={`${BUTTON.primary} gap-1.5`}>
            <Send className="size-4" aria-hidden /> {busy ? dict.signIn.checking : t.check}
          </button>
        </div>
      </form>
      {error && (
        <div role="alert" className="mt-3 rounded-[10px] bg-verdict-amber/10 px-3 py-2 text-sm">
          {error}
          {waiting && <button onClick={() => send(true)} disabled={busy} className="ml-1 font-medium text-primary underline underline-offset-2">{t.closeAndSend}</button>}
        </div>
      )}
    </section>
  );
}

function CaseList({ cases, open, onOpen }: { cases: VdCase[]; open: number | null; onOpen: (id: number) => void }) {
  const still = useReducedMotion();
  const dict = useT();
  const t = dict.vd;
  if (!cases.length) return <p className="rounded-[16px] border border-dashed border-line px-5 py-6 text-center text-sm text-muted">{t.empty}</p>;
  return (
    <section aria-labelledby="cases-h">
      <h2 id="cases-h" className="mb-2 px-1 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">{t.yourCases}</h2>
      <ul className="grid grid-cols-[minmax(0,1fr)] gap-2">
        <AnimatePresence initial={false}>
          {cases.map((c) => {
            const Need = c.needs && NEEDS[c.needs];
            return (
              <motion.li key={c.id} layout={!still} initial={still ? false : { opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} transition={SPRING}>
                <button
                  onClick={() => onOpen(c.id)}
                  aria-current={open === c.id ? "true" : undefined}
                  className={`w-full rounded-[14px] border bg-white px-4 py-3 text-left transition-colors hover:border-primary aria-[current=true]:border-primary aria-[current=true]:bg-primary-soft/40 ${c.verdict === "RED" ? "red-alert border-verdict-red/60" : Need ? "border-verdict-amber/70" : "border-line"}`}
                >
                  <span className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
                    <span className="code text-[13px] text-muted">{c.code} · {day(c.created_at, dict.common.locale)}</span>
                    {c.verdict && <VerdictBadge verdict={c.verdict} size="sm" label={c.verdict === "AMBER" && c.status === "approved" ? t.approved : undefined} />}
                  </span>
                  <span className="mt-1 block truncate font-medium">{patientLine(c, t.who)}</span>
                  {Need && c.needs ? (
                    <span className="mt-1.5 inline-flex items-center gap-1.5 text-sm font-medium text-ink"><Need className="size-4 text-verdict-amber" aria-hidden /> {t.needs[c.needs]}</span>
                  ) : (
                    <span className="mt-1 block text-sm text-muted">{t.status[c.status] ?? c.status}</span>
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
  const t = useT().vd;
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "nearest" }); // braces: newer browsers return a Promise here, which React would call as a cleanup
  }, [count, still]);

  return (
    <section aria-labelledby="thread-h" className={`overflow-hidden rounded-[20px] border bg-white ${c.verdict === "RED" ? "red-alert border-verdict-red/60" : "border-line"}`}>
      <header className="flex items-center gap-3 border-b border-line px-4 py-3">
        <button onClick={onBack} className="grid size-11 shrink-0 place-items-center rounded-[10px] hover:bg-primary-soft lg:hidden" aria-label={t.back}><ArrowLeft className="size-5" aria-hidden /></button>
        <div className="min-w-0 flex-1">
          <h2 id="thread-h" className="truncate font-display text-lg font-semibold">{patientLine(c, t.who)}</h2>
          <p className="code text-[13px] text-muted">{t.case} {c.code} · {t.status[c.status] ?? c.status}</p>
        </div>
        {c.verdict && <span className="hidden sm:block"><VerdictBadge verdict={c.verdict} size="sm" /></span>}
      </header>

      {c.verdict === "RED" && (
        <a href="tel:999" className="flex items-center justify-center gap-2 bg-verdict-red-strong px-4 py-2.5 font-medium text-paper">
          <Siren className="size-4" aria-hidden /> {t.referNow} <Phone className="size-4" aria-hidden />
        </a>
      )}

      <ol className="grid max-h-[min(60vh,560px)] gap-2 overflow-y-auto bg-paper/60 px-3 py-4 sm:px-5" aria-label={t.messages}>
        <AnimatePresence initial={false}>
          {c.messages.map((m) => (
            <motion.li key={m.id} initial={still ? false : { opacity: 0, y: 10, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={SPRING}>
              <span className={`mb-0.5 block px-1 text-[11px] text-muted ${m.direction === "in" ? "text-right" : ""}`}>{m.direction === "in" ? t.you : "Ashwas"}</span>
              <SmsBubble text={m.text} out={m.direction === "in"} time={time(m.at)} />
            </motion.li>
          ))}
        </AnimatePresence>
        <li ref={end} aria-hidden />
      </ol>

      <div className="border-t border-line p-4 sm:px-5">
        <Action c={c} onChanged={onChanged} />
        <p className="mt-3 text-[12px] text-muted">{status?.applink === "mock" ? t.sandboxNote : t.liveNote} {t.rulesNote}</p>
      </div>
    </section>
  );
}

/** The one thing this case is waiting for, if anything. */
function Action({ c, onChanged }: { c: VdCase; onChanged: (c: VdCase) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const t = useT().vd;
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
  if (c.status === "amber_pending") return <p className="flex items-start gap-2 text-sm"><Stethoscope className="mt-0.5 size-4 shrink-0 text-verdict-amber" aria-hidden /> {t.reviewing}</p>;
  if (c.kemon_achen) {
    return (
      <p className="flex items-start gap-2 text-sm">
        <HeartPulse className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
        {c.kemon_achen === "running" ? t.kaRunning : t.kaWaiting}
      </p>
    );
  }
  return null;
}

function Reply({ doctor, busy, onSend }: { doctor: boolean; busy: boolean; onSend: (text: string, done: () => void) => void }) {
  const [text, setText] = useState("");
  const dict = useT();
  return (
    <form className="grid grid-cols-[minmax(0,1fr)] gap-2" onSubmit={(e) => { e.preventDefault(); onSend(text, () => setText("")); }}>
      <label htmlFor="reply" className="text-sm font-medium">{doctor ? dict.vd.answerDoctor : dict.vd.answerAshwas}</label>
      <div className="flex gap-2">
        <input id="reply" required minLength={2} maxLength={480} value={text} onChange={(e) => setText(e.target.value)} placeholder={doctor ? "na, buke tana nai" : "14 kg"} className="min-h-11 min-w-0 flex-1 rounded-[10px] border border-line bg-paper px-3 font-mono text-[14px] focus:border-primary" />
        <button disabled={busy || text.trim().length < 2} className={`${BUTTON.primary} gap-1.5`}><Send className="size-4" aria-hidden /> {dict.phone.send}</button>
      </div>
    </form>
  );
}

function Pay({ c, busy, onPay }: { c: VdCase; busy: boolean; onPay: (otp: string) => void }) {
  const [otp, setOtp] = useState(c.sandbox_otp ?? "");
  const dict = useT();
  const t = dict.vd;
  return (
    <form className="grid grid-cols-[minmax(0,1fr)] gap-2" onSubmit={(e) => { e.preventDefault(); onPay(otp); }}>
      <label htmlFor="otp" className="text-sm font-medium">{t.payLabel}</label>
      {c.sandbox_otp && <p className="rounded-[10px] bg-primary-soft px-3 py-2 text-sm">{t.paySandbox}</p>}
      <div className="flex gap-2">
        <input id="otp" required inputMode="numeric" pattern="\d{4,8}" maxLength={8} value={otp} onChange={(e) => setOtp(asciiDigits(e.target.value))} className="code min-h-11 w-36 rounded-[10px] border border-line bg-paper px-3 tracking-[0.3em] focus:border-primary" />
        <button disabled={busy} className={BUTTON.primary}>{busy ? dict.signIn.checking : t.pay}</button>
      </div>
    </form>
  );
}

function Dispense({ c, busy, onDone }: { c: VdCase; busy: boolean; onDone: (given: string[]) => void }) {
  const [given, setGiven] = useState(() => new Set(c.medicines.map((m) => m.name)));
  const dict = useT();
  const toggle = (n: string) => setGiven((g) => { const next = new Set(g); if (next.has(n)) next.delete(n); else next.add(n); return next; });
  return (
    <form className="grid grid-cols-[minmax(0,1fr)] gap-3" onSubmit={(e) => { e.preventDefault(); onDone([...given]); }}>
      <p className="text-sm"><strong className="font-medium">{dict.vd.whichGiven}</strong> {dict.vd.remindersFollow}</p>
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
      <button disabled={busy || !given.size} className={`${BUTTON.primary} justify-self-start gap-1.5`}><PackageCheck className="size-4" aria-hidden /> {busy ? `${dict.common.saving}…` : dict.vd.confirm}</button>
    </form>
  );
}

function Enrol({ busy, onEnrol }: { busy: boolean; onEnrol: (b: { patient_phone: string; family_phone: string; patient_name: string }) => void }) {
  const [b, setB] = useState({ patient_phone: "", family_phone: "", patient_name: "" });
  const field = "mt-1 block min-h-11 w-full rounded-[10px] border border-line bg-paper px-3 focus:border-primary";
  const set = (k: keyof typeof b) => (e: React.ChangeEvent<HTMLInputElement>) => setB({ ...b, [k]: k === "patient_name" ? e.target.value : asciiDigits(e.target.value) });
  const t = useT().vd;
  return (
    <form className="grid grid-cols-[minmax(0,1fr)] gap-3" onSubmit={(e) => { e.preventDefault(); onEnrol(b); }}>
      <p className="text-sm"><strong className="font-medium">Kemon Achen:</strong> {t.kaIntro}</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="text-sm font-medium">{t.patientName}<input maxLength={60} value={b.patient_name} onChange={set("patient_name")} className={field} /></label>
        <label className="text-sm font-medium">{t.patientNumber}<input required type="tel" pattern="01[3-9]\d{8}" maxLength={11} value={b.patient_phone} onChange={set("patient_phone")} placeholder="01XXXXXXXXX" className={`${field} code`} /></label>
        <label className="text-sm font-medium">{t.familyNumber}<input required type="tel" pattern="01[3-9]\d{8}" maxLength={11} value={b.family_phone} onChange={set("family_phone")} placeholder="01XXXXXXXXX" className={`${field} code`} /></label>
      </div>
      <button disabled={busy} className={`${BUTTON.primary} justify-self-start gap-1.5`}><HeartPulse className="size-4" aria-hidden /> {busy ? t.starting : t.startKa}</button>
    </form>
  );
}

function Learning({ profile }: { profile: VdMe }) {
  const t = useT().vd;
  return (
    <section aria-labelledby="learn-h" className="reveal rounded-[16px] border border-line bg-white p-5">
      <h2 id="learn-h" className="flex items-center gap-2 font-display text-lg font-semibold"><BookOpen className="size-4 text-primary" aria-hidden /> {t.learned}</h2>
      {profile.learning.length ? (
        <ul className="stagger mt-3 grid gap-3">
          {profile.learning.map((x) => (
            <li key={x.topic} className="text-sm">
              <span className="font-medium">{x.title}</span>
              <span className="block text-muted">
                {t.corrected(x.mistakes, x.right_since_last, x.repeated_after_lesson)}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-muted">{t.noLessons}</p>
      )}
    </section>
  );
}

function EmptyThread() {
  const t = useT().vd;
  return (
    <div className="grid min-h-[420px] place-items-center rounded-[20px] border border-dashed border-line px-8 text-center">
      <div className="max-w-sm">
        <MessageSquareReply className="mx-auto size-8 text-primary" aria-hidden />
        <p className="mt-3 font-display text-xl font-semibold">{t.emptyTitle}</p>
        <p className="mt-2 text-sm text-muted">{t.emptyText}</p>
      </div>
    </div>
  );
}
