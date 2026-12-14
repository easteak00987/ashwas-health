"use client";

import { Decision } from "@/components/Decision";
import { AlertTriangle, BookOpen, Check, MessageSquare, Pill, Printer, Send, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { SmsBubble } from "@/components/SmsBubble";
import { CardSkeleton, ConfirmButton, CopyButton, Loading, Tel } from "@/components/ui";
import { VerdictBadge } from "@/components/VerdictBadge";
import { api, post, type AuditRow, type CaseDetail as Detail } from "@/lib/api";
import { patientLine, pretty, smsParts } from "@/lib/format";

const VITAL_LABEL: Record<string, string> = {
  temp_f: "Temp °F", resp_rate: "Resp /min", bp_sys: "BP sys", bp_dia: "BP dia", pulse: "Pulse", spo2: "SpO₂ %", glucose_mmol: "Glucose mmol/L",
};

function Section({ title, icon, children }: { title: string; icon?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="border-t border-line py-4">
      <h3 className="mb-2 flex items-center gap-1.5 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">
        {icon}
        {title}
      </h3>
      {children}
    </section>
  );
}

export function CaseDetail({ id, version, onChanged, toast }: { id: number; version?: string; onChanged: () => void; toast: (t: string, ok?: boolean) => void }) {
  const [c, setC] = useState<Detail | null>(null);
  const [test,setTest] = useState("");
  const [mode, setMode] = useState<"draft" | "own">("draft");
  const [plan, setPlan] = useState("");
  const [question, setQuestion] = useState("");
  const [audit, setAudit] = useState<AuditRow[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true; // a new case remounts this component (key={id}), so state starts empty
    Promise.all([api<Detail>(`/cases/${id}`), api<AuditRow[]>(`/audit?case_id=${id}`)]).then(
      ([d, a]) => {
        if (!alive) return;
        setC(d);
        setAudit(a);
      },
      (e) => alive && setError(String(e)),
    );
    return () => {
      alive = false;
    };
  }, [id, version]); // version: the case's updated_at, so an answer from the village doctor shows up

  async function ask() {
    if (!c || !question.trim()) return;
    setBusy(true);
    setError("");
    try {
      setC(await post<Detail>(`/cases/${c.id}/ask`, { text: question.trim() }));
      setAudit(await api<AuditRow[]>(`/audit?case_id=${c.id}`));
      setQuestion("");
      toast(`Question sent to ${c.village_doctor} by SMS. The case is now yours; their answer appears here.`, true);
      onChanged();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  async function act(kind: "approve" | "escalate") {
    if (!c) return;
    setBusy(true);
    setError("");
    try {
      const d = await post<Detail>(`/cases/${c.id}/${kind}`, { text: kind === "approve" && edited ? plan : undefined, test: kind==="approve" && !edited && test ? test : undefined, days: test==="bp"?7:90 });
      setC(d);
      setAudit(await api<AuditRow[]>(`/audit?case_id=${c.id}`));
      toast(kind === "approve" ? `Case ${c.code} approved. Reply sent to ${c.village_doctor}.` : `Case ${c.code} escalated to RED. Referral sent.`, kind === "approve");
      onChanged();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  if (error && !c) return <p role="alert" className="p-6 text-sm text-verdict-red-strong">{error}</p>;
  if (!c) return <Loading label="Loading case"><CardSkeleton lines={6} className="p-5" /></Loading>;

  const pending = c.status === "amber_pending";
  const edited = mode === "own";
  const thread = c.messages.slice(1); // the first message is the case itself, shown above
  const vitals = Object.entries(c.extraction?.vitals ?? {}).filter(([, v]) => v != null);

  return (
    <article className="print-sheet rounded-[16px] border border-line bg-white px-5 pb-5 shadow-[0_1px_2px_rgb(0_0_0/0.04)]" aria-labelledby="case-title">
      <header className="flex flex-wrap items-start gap-3 py-4">
        <div className="min-w-[14rem] flex-1">
          <p className="flex flex-wrap items-center gap-x-1 font-mono text-[13px] text-muted">Case {c.code} <CopyButton value={c.code} label={`Copy case code ${c.code}`} /> · from {c.village_doctor}, {c.union}</p>
          <h2 id="case-title" className="mt-0.5 font-display text-2xl font-semibold tracking-tight">{patientLine(c.patient)}</h2>
        </div>
        {c.verdict && <VerdictBadge verdict={c.verdict} label={pending ? "Needs your review" : c.status === "approved" ? "Approved" : undefined} />}
        {!pending && (
          <button onClick={() => window.print()} className="no-print inline-flex min-h-11 items-center gap-1.5 whitespace-nowrap rounded-[10px] border border-line px-3 text-sm">
            <Printer className="size-4" aria-hidden /> Print
          </button>
        )}
      </header>

      <div className="flex flex-wrap gap-1.5 pb-4">
        {c.danger_signs.map((d) => (
          <span key={d} className="inline-flex items-center gap-1 rounded-full border border-verdict-red/40 px-2.5 py-0.5 text-[13px] text-verdict-red-strong">
            <AlertTriangle className="size-3" aria-hidden /> {pretty(d)}
          </span>
        ))}
        {c.symptoms.map((s) => (
          <span key={s} className="rounded-full bg-primary-soft px-2.5 py-0.5 text-[13px]">{pretty(s)}</span>
        ))}
        {vitals.map(([k, v]) => (
          <span key={k} className="rounded-full border border-line px-2.5 py-0.5 font-mono text-[13px]">
            {VITAL_LABEL[k] ?? k} {v}
          </span>
        ))}
      </div>

      <Section title="Village doctor's message">
        <div className="max-w-md rounded-xl bg-line/50 p-2"><SmsBubble text={c.raw_text} /></div>
      </Section>

      <Section title="AI summary" icon={<span className="rounded bg-ink px-1 font-mono text-[10px] text-paper">AI</span>}>
        <p className="whitespace-pre-line text-[15px] leading-relaxed">{c.ai_summary}</p>
        <Decision trace={c.trace} />
        {c.extraction && (
          <p className="mt-1 text-[13px] text-muted">Reading confidence {Math.round(c.extraction.confidence * 100)}% · language {c.extraction.language}</p>
        )}
      </Section>

      <Section title="Planned by village doctor" icon={<Pill className="size-3.5" aria-hidden />}>
        <ul className="grid gap-1 text-[15px]">
          {(c.extraction?.planned_drugs ?? []).map((d, i) => (
            <li key={i}>
              <span className="font-medium">{d.brand ?? d.raw}</span>
              {d.generic && <span className="text-muted"> → {d.generic}</span>}
              {d.dose_text && <span className="font-mono text-[13px] text-muted"> · {d.dose_text}</span>}
              {!d.generic && <span className="ml-1 text-verdict-amber">(not in drug list)</span>}
            </li>
          ))}
          {!c.extraction?.planned_drugs.length && <li className="text-muted">No medicine planned</li>}
        </ul>
      </Section>

      <Section title="Rules that fired" icon={<BookOpen className="size-3.5" aria-hidden />}>
        {c.rule_hits.length === 0 && <p className="text-[15px] text-muted">None: the plan matches the guideline table.</p>}
        <ul className="grid gap-2.5">
          {c.rule_hits.map((h) => (
            <li key={h.id} className="grid gap-0.5">
              <div className="flex flex-wrap items-center gap-2">
                <VerdictBadge verdict={h.verdict} size="sm" label={h.id.replace(/^(RED|AMBER)_/, "").replaceAll("_", " ").toLowerCase()} />
              </div>
              <p className="text-[15px]">{h.description}</p>
              <p className="text-[13px] text-muted">Guideline: {h.source}</p>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Plan the rules allow">
        {c.plan_text.length ? (
          <ul className="grid gap-1 font-mono text-[13px]">
            {c.plan_text.map((t) => <li key={t}>{t}</li>)}
          </ul>
        ) : (
          <p className="text-[15px] text-muted">{c.verdict === "RED" ? "Refer now. No medicine by SMS." : "No medicine."}</p>
        )}
        {!!c.notes?.length && (
          <ul className="mt-2 grid gap-1 text-sm">
            {c.notes.map((n) => <li key={n} className="border-l-2 border-verdict-amber pl-2">{n}</li>)}
          </ul>
        )}
        {c.facility && (
          <p className="mt-2 text-sm">Referral: <strong>{c.facility.name}</strong> ({c.facility.type}){c.facility.phone && <> · <Tel phone={c.facility.phone} /></>} · Ambulance <Tel phone="999" /></p>
        )}
      </Section>

      {(pending || thread.length > 1) && (
        <Section title={`Conversation with ${c.village_doctor}`} icon={<MessageSquare className="size-3.5" aria-hidden />}>
          <ol className="grid max-w-xl gap-2" aria-label="SMS between Ashwas and the village doctor">
            {thread.map((m, i) => (
              <li key={i} className={`max-w-[85%] rounded-[14px] px-3 py-2 text-[14px] leading-snug ${m.direction === "in" ? "justify-self-start bg-line/60" : "justify-self-end bg-primary-soft"}`}>
                <span className="mb-0.5 block text-[12px] text-muted">{m.direction === "in" ? c.village_doctor : "Ashwas SMS"} · {m.at.slice(11, 16)}</span>
                {m.text}
              </li>
            ))}
          </ol>
          {pending && (
            <form className="mt-3 flex max-w-xl gap-2" onSubmit={(e) => { e.preventDefault(); ask(); }}>
              <label htmlFor="ask" className="sr-only">Question for the village doctor</label>
              <input id="ask" value={question} maxLength={300} onChange={(e) => setQuestion(e.target.value)} placeholder={`Ask ${c.village_doctor} before you decide, e.g. Is there chest indrawing?`} className="min-h-11 min-w-0 flex-1 rounded-[10px] border border-line bg-paper px-3 text-[14px] focus:border-primary" />
              <button disabled={busy || question.trim().length < 3} className="inline-flex min-h-11 items-center gap-1.5 whitespace-nowrap rounded-[10px] border border-primary px-3 text-sm font-medium text-primary disabled:opacity-50">
                <Send className="size-4" aria-hidden /> Ask by SMS
              </button>
            </form>
          )}
          {pending && <p className="mt-1 text-[13px] text-muted">Sent as SMS. They reply with the case code first; asking makes this case yours alone.</p>}
        </Section>
      )}

      {pending ? (
        <Section title="Your decision">
          <div role="radiogroup" aria-label="How to reply" className="mb-3 inline-flex rounded-[10px] bg-primary-soft/60 p-1 text-sm">
            {(["draft", "own"] as const).map((m) => (
              <button key={m} role="radio" aria-checked={mode === m} onClick={() => setMode(m)} className="whitespace-nowrap rounded-[8px] px-3 py-1.5 aria-checked:bg-white aria-checked:font-medium aria-checked:shadow-sm">
                {m === "draft" ? "Approve the AI draft" : "Write your own plan"}
              </button>
            ))}
          </div>
          {mode === "draft" ? (
            <>
              <div className="max-w-md rounded-xl bg-line/50 p-2"><SmsBubble text={c.draft_reply} /></div>
              <p className="mt-1 text-[13px] text-muted">{c.draft_reply.length} characters · {smsParts(c.draft_reply)} SMS · the rules wrote this plan</p>
              <label className="mt-2 block text-sm">Follow-up after enrolment <select className="ml-1 rounded border p-2" value={test} onChange={e=>setTest(e.target.value)}>
                <option value="">None</option><option value="bp">BP in 7 days</option><option value="hba1c">HbA1c in 90 days</option>
              </select></label>
            </>
          ) : (
            <>
              <label htmlFor="plan" className="sr-only">Your plan</label>
              <textarea
                id="plan"
                value={plan}
                onChange={(e) => setPlan(e.target.value)}
                rows={4}
                maxLength={400}
                placeholder="Write as you would on a prescription, e.g. Amoxicillin syrup 250 mg BD x 5 days. Paracetamol 120 mg if fever. Review in 2 days, refer if fast breathing gets worse."
                className="w-full rounded-[10px] border border-line bg-paper p-3 text-[14px] leading-relaxed focus:border-primary"
              />
              <p className="mt-1 text-[13px] text-muted">The AI writes it in plain Banglish for {c.village_doctor}. It may not add, drop or change a medicine or a number; if it tries, your words are sent as written.</p>
            </>
          )}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button onClick={() => act("approve")} disabled={busy || (edited && plan.trim().length < 3)} className="inline-flex whitespace-nowrap min-h-11 items-center gap-1.5 rounded-[10px] bg-primary px-4 font-medium text-paper disabled:opacity-50">
              {edited ? <Send className="size-4" aria-hidden /> : <Check className="size-4" aria-hidden />}
              {edited ? `Send your plan to ${c.village_doctor}` : `Approve and send to ${c.village_doctor}`}
            </button>
            <span className="flex-1" />
            <ConfirmButton
              label={<><ShieldAlert className="size-4" aria-hidden /> Escalate to RED</>}
              question={`Send refer-now to ${c.village_doctor}?`}
              confirmLabel="Yes, escalate"
              busy={busy}
              onConfirm={() => act("escalate")}
              className="inline-flex min-h-11 items-center gap-1.5 whitespace-nowrap rounded-[10px] border border-verdict-red/50 px-3 text-sm text-verdict-red-strong"
            />
          </div>
          {error && <p role="alert" className="mt-2 text-sm text-verdict-red-strong">{error}</p>}
        </Section>
      ) : (
        c.final_reply && (
          <Section title="Reply sent">
            <div className="max-w-md rounded-xl bg-line/50 p-2"><SmsBubble text={c.final_reply} /></div>
          </Section>
        )
      )}

      <Section title="Audit trail">
        <ol className="grid gap-1.5 text-sm">
          {[...audit].reverse().map((a) => (
            <li key={a.id} className="grid grid-cols-[5.5rem_4.5rem_minmax(0,1fr)] gap-2 [overflow-wrap:anywhere]">
              <span className="font-mono text-[13px] text-muted">{a.at.slice(5, 16).replace("T", " ")}</span>
              <span className="font-mono text-[13px] uppercase text-muted">{a.kind}</span>
              <span className={a.kind === "doctor" ? "font-medium" : ""}>{a.summary}</span>
            </li>
          ))}
        </ol>
      </Section>
    </article>
  );
}
