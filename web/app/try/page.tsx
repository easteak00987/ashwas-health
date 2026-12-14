"use client";

import { ChevronRight, FastForward, Play, RotateCcw } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { ButtonPhone, USSD_CODE, type PhoneMsg, type UssdScreen } from "@/components/ButtonPhone";
import { SANDBOX_URL, useStatus } from "@/lib/status";
import { api, post, type OutMsg, type ScenarioFile, type Step } from "@/lib/api";

type Who = "vd" | "patient" | "family";
const WHO: Who[] = ["vd", "patient", "family"];
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const hhmm = (iso: string) => iso.slice(11, 16);

export default function TryPage() {
  const { status } = useStatus();
  if (status?.env !== "production") return <Player timeTravel={status?.time_acceleration ?? false} />;
  return (
    <>
      <AppHeader />
      <main id="main" className="mx-auto w-full max-w-xl flex-1 px-5 py-16">
        <h1 className="font-display text-[32px] font-bold tracking-tight">Try Ashwas</h1>
        <p className="mt-3 text-muted">
          Send a case from a button phone and see what Ashwas replies. The try-it version runs separately from the live service, so nothing you
          send reaches a real patient.
        </p>
        {SANDBOX_URL && (
          <a href={`${SANDBOX_URL}/try`} className="mt-6 inline-flex min-h-11 items-center whitespace-nowrap rounded-[10px] bg-primary px-5 font-medium text-paper">
            Open the try-it version
          </a>
        )}
      </main>
    </>
  );
}

function Player({ timeTravel }: { timeTravel: boolean }) {
  const [file, setFile] = useState<ScenarioFile | null>(null);
  const [msgs, setMsgs] = useState<Record<string, PhoneMsg[]>>({});
  const [ussd, setUssd] = useState<Record<string, UssdScreen | null>>({});
  const ussdSessions = useRef<Record<string, string>>({}); // phone -> open session id
  const [busy, setBusy] = useState<Who | null>(null);
  const [library,setLibrary]=useState<{id:string;text:string;source:{title:string}}[]>([]);
  useEffect(()=>{api<typeof library>("/demo/case-library").then(setLibrary,()=>setLibrary([]));},[]);
  const [scenarioId, setScenarioId] = useState("green");
  const [stepIdx, setStepIdx] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState("");
  const lastId = useRef(0);
  const otps = useRef<Record<string, string>>({});
  const loaded = useRef(false); // messages from the first poll are history: no Flash popup for them

  const poll = useCallback(async () => {
    const fresh = await api<OutMsg[]>(`/demo/outbox?after_id=${lastId.current}`);
    const live = loaded.current;
    loaded.current = true;
    if (!fresh.length) return;
    lastId.current = fresh[fresh.length - 1].id;
    for (const m of fresh) {
      if (m.channel === "ussd" && live && m.session_id && ussdSessions.current[m.to] === m.session_id) {
        setUssd((u) => ({ ...u, [m.to]: { session: m.session_id!, text: m.text, final: m.ussd_op === "mt-fin" } }));
      }
    }
    setMsgs((prev) => {
      const next = { ...prev };
      for (const m of fresh.filter((x) => x.channel !== "ussd")) {
        if (m.channel === "otp") otps.current[m.to] = m.text.match(/\d{4}/)?.[0] ?? "";
        if (next[m.to]?.some((x) => x.key === `in-${m.id}`)) continue; // overlapping polls return the same rows
        next[m.to] = [...(next[m.to] ?? []), { key: `in-${m.id}`, text: m.text, out: false, time: hhmm(m.at), channel: m.channel, fresh: live }];
      }
      return next;
    });
  }, []);

  useEffect(() => {
    api<ScenarioFile>("/demo/scenarios").then(setFile, (e) => setError(String(e)));
    poll().catch(() => {});
    const t = setInterval(() => poll().catch(() => {}), 1200);
    return () => clearInterval(t);
  }, [poll]);

  async function ussdSend(who: Who, text: string) {
    if (!file) return;
    const number = file.phones[who].number;
    try {
      await post("/applink/ussd/receive", { sessionId: ussdSessions.current[number], from: number, text });
      await poll();
    } catch (e) {
      setError(String(e));
    }
  }

  function ussdClose(number: string) {
    delete ussdSessions.current[number];
    setUssd((u) => ({ ...u, [number]: null }));
  }

  async function sendSms(who: Who, text: string) {
    if (!file) return;
    const number = file.phones[who].number;
    const eventId = crypto.getRandomValues(new Uint32Array(1))[0];
    if (/^\*[\d*]+#$/.test(text)) {
      ussdSessions.current[number] = `sim-${number}-${eventId}`;
      return ussdSend(who, "");
    }
    setBusy(who);
    setError("");
    const now = new Date().toTimeString().slice(0, 5);
    setMsgs((p) => ({ ...p, [number]: [...(p[number] ?? []), { key: `out-${eventId}`, text, out: true, time: now, channel: "sms" }] }));
    try {
      await post("/applink/sms/receive", { from: number, text });
      await poll();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(null);
    }
  }

  async function runStep(step: Step) {
    if (!file) return;
    if (step.sms && step.who) {
      const text = step.sms.replace("{otp}", otps.current[file.phones[step.who].number] ?? "0000");
      return sendSms(step.who, text);
    }
    try {
      if (step.action === "approve") {
        await post("/demo/approve");
      } else if (step.action === "advance") {
        await post("/demo/advance", { hours: step.hours ?? 24 });
      } else if (step.action === "summary") {
        await post("/demo/summary", { phone: file.phones.patient.number });
      }
      await poll();
    } catch (e) {
      setError(String(e));
    }
  }

  const scenario = file?.scenarios.find((s) => s.id === scenarioId);
  const step = scenario?.steps[stepIdx];
  const done = scenario ? stepIdx >= scenario.steps.length : false;

  async function next() {
    if (!step) return;
    await runStep(step);
    setStepIdx((i) => i + 1);
  }

  async function playAll() {
    if (!scenario) return;
    setPlaying(true);
    for (let i = stepIdx; i < scenario.steps.length; i++) {
      setStepIdx(i);
      await runStep(scenario.steps[i]);
      setStepIdx(i + 1);
      await sleep(1400);
    }
    setPlaying(false);
  }

  async function reset() {
    await post("/demo/reset");
    lastId.current = 0;
    otps.current = {};
    ussdSessions.current = {};
    setUssd({});
    setMsgs({});
    setStepIdx(0);
    setError("");
  }

  return (
    <>
      <AppHeader />
      <main id="main" className="relative flex-1">
        <div className="dither pointer-events-none absolute inset-0 opacity-40" aria-hidden />
        <div className="relative mx-auto max-w-[1240px] px-5 py-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="font-display text-[32px] font-bold tracking-tight">
                Try it <em className="font-serif font-normal">on any phone.</em>
              </h1>
              <a className="underline" href="/try/ai-report">Case library report</a> · Use fictional data only
              <p className="mt-1 max-w-2xl text-muted">
                Send a case from a button phone and see what Ashwas replies. This is a sandbox: nothing here reaches a real patient. Type an SMS,
                or play a scenario step by step. AMBER cases
                land in <Link href="/doctor" className="text-primary underline underline-offset-2">Ashwas Doctor</Link>. Once a patient is
                enrolled in Kemon Achen, send <code className="font-mono text-ink">MENU</code>, <code className="font-mono text-ink">BP 150/95</code> or{" "}
                <code className="font-mono text-ink">OSHUDH</code> from their phone, or try the USSD menu at <code className="font-mono text-ink">{USSD_CODE}</code>{" "}
                (sandbox only until Applink assigns our code).
              </p>
            </div>
          </div>

          <details className="mt-5 rounded-xl border border-line bg-white/70 p-4">
            <summary className="cursor-pointer font-medium">Case library · {library.length} unreviewed examples</summary>
            <div className="max-h-64 overflow-y-auto">{library.map(row=><article className="border-b border-line py-3" key={row.id}>
              <p>{row.text}</p><small>{row.source.title}</small>
              <button type="button" disabled={playing || !!busy} onClick={()=>sendSms("vd",row.text)} className="ml-3 underline">Send example</button>
            </article>)}</div>
          </details>
          <section aria-label="Scenario player" className="mt-6 rounded-[16px] border border-line bg-white/70 p-4 shadow-[0_1px_2px_rgb(0_0_0/0.04)]">
            <div className="flex flex-wrap items-center gap-3">
              <label className="text-sm font-medium" htmlFor="scenario">Scenario</label>
              <select
                id="scenario"
                value={scenarioId}
                onChange={(e) => {
                  setScenarioId(e.target.value);
                  setStepIdx(0);
                }}
                className="min-h-11 min-w-0 max-w-full rounded-[10px] border border-line bg-paper px-3 text-sm"
              >
                {file?.scenarios.map((s) => (
                  <option key={s.id} value={s.id}>{s.title}</option>
                ))}
              </select>
              <button onClick={next} disabled={!step || playing || !!busy} className="inline-flex whitespace-nowrap min-h-11 items-center gap-1.5 rounded-[10px] bg-primary px-4 text-sm font-medium text-paper disabled:opacity-40">
                Next step <ChevronRight className="size-4" aria-hidden />
              </button>
              <button onClick={playAll} disabled={done || playing || !!busy} className="inline-flex whitespace-nowrap min-h-11 items-center gap-1.5 rounded-[10px] border border-line px-4 text-sm disabled:opacity-40">
                <Play className="size-4" aria-hidden /> Play all
              </button>
              {timeTravel && (
                <button onClick={() => runStep({ action: "advance", hours: 24, note: "" })} disabled={playing} className="inline-flex min-h-11 items-center gap-1.5 whitespace-nowrap rounded-[10px] border border-line px-4 text-sm disabled:opacity-40" title="Move the sandbox clock forward one day">
                  <FastForward className="size-4" aria-hidden /> +1 day
                </button>
              )}
              <button onClick={reset} disabled={playing} className="ml-auto inline-flex min-h-11 items-center gap-1.5 rounded-[10px] px-3 text-sm text-muted hover:text-ink disabled:opacity-40">
                <RotateCcw className="size-4" aria-hidden /> Start over
              </button>
            </div>
            {scenario && (
              <ol className="mt-4 grid gap-1.5 text-sm">
                {scenario.steps.map((s, i) => (
                  <li key={i} className={`flex gap-3 rounded-lg px-2 py-1.5 ${i === stepIdx ? "bg-primary-soft" : i < stepIdx ? "text-muted" : ""}`}>
                    <span className="w-5 shrink-0 font-mono text-[13px] leading-5 text-muted">{i + 1}</span>
                    <span>
                      {s.sms && (
                        <code className={`mr-2 rounded bg-ink px-1.5 py-0.5 text-[13px] text-paper ${/[ঀ-৿]/.test(s.sms) ? "font-bangla" : "font-mono"}`}>
                          {file?.phones[s.who!].label}: {s.sms}
                        </code>
                      )}
                      {s.note}
                    </span>
                  </li>
                ))}
              </ol>
            )}
            {error && <p role="alert" className="mt-3 text-sm text-verdict-red-strong">{error}</p>}
          </section>

          <div className="mt-10 grid justify-items-center gap-10 md:grid-cols-2 xl:grid-cols-3">
            {file &&
              WHO.map((w) => (
                <ButtonPhone
                  key={w}
                  label={file.phones[w].label}
                  name={file.phones[w].name}
                  number={file.phones[w].number}
                  messages={msgs[file.phones[w].number] ?? []}
                  busy={busy === w}
                  highlight={step?.who === w}
                  onSend={(t) => sendSms(w, t)}
                  ussd={ussd[file.phones[w].number]}
                  onUssd={(t) => ussdSend(w, t)}
                  onUssdClose={() => ussdClose(file.phones[w].number)}
                />
              ))}
          </div>
        </div>
      </main>
    </>
  );
}
