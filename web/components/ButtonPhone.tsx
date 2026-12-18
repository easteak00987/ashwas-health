"use client";

import { Decision } from "@/components/Decision";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { SmsBubble } from "./SmsBubble";
import { useT } from "@/lib/i18n";

export type PhoneMsg = { key: string; text: string; out: boolean; time: string; channel: string; fresh?: boolean };
export type UssdScreen = { session: string; text: string; final: boolean };
import { USSD_CODE } from "@/lib/status";

export { USSD_CODE };

const KEYS = [
  ["1", ""], ["2", "abc"], ["3", "def"],
  ["4", "ghi"], ["5", "jkl"], ["6", "mno"],
  ["7", "pqrs"], ["8", "tuv"], ["9", "wxyz"],
  ["*", ""], ["0", "+"], ["#", ""],
];

// An illustrated, unbranded button phone. Its LCD screen shows the SMS thread; the keypad types digits.
export function ButtonPhone({
  label, name, number, messages, onSend, busy, highlight, ussd, onUssd, onUssdClose,
}: {
  label: string; name: string; number: string; messages: PhoneMsg[];
  onSend: (text: string) => Promise<void> | void; busy?: boolean; highlight?: boolean;
  ussd?: UssdScreen | null; onUssd?: (text: string) => void; onUssdClose?: () => void;
}) {
  const t = useT().phone;
  const [draft, setDraft] = useState("");
  const [ussdDraft, setUssdDraft] = useState("");
  const [closed, setClosed] = useState<Set<string>>(new Set());
  // The newest Flash SMS that arrived live and has not been closed shows full-screen.
  const flash = messages.findLast((m) => m.channel === "flash" && m.fresh && !closed.has(m.key)) ?? null;
  // A RED reply that just arrived: the phone glows red and a refer-now strip blinks for a few seconds.
  const alarm = messages.findLast((m) => !m.out && m.fresh && /^Ashwas \w+: RED!/.test(m.text) && !closed.has(m.key)) ?? null;
  useEffect(() => {
    if (!alarm) return;
    const t = setTimeout(() => setClosed((c) => new Set(c).add(alarm.key)), 8000);
    return () => clearTimeout(t);
  }, [alarm]);
  const screen = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    screen.current?.scrollTo({ top: screen.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function send() {
    const text = draft.trim();
    if (!text || busy) return;
    setDraft("");
    await onSend(text);
  }

  return (
    <figure className="flex flex-col items-center gap-3">
      <figcaption className="text-center">
        <span className="block text-[13px] font-semibold uppercase tracking-[0.14em] text-muted">{label}</span>
        <span className="block font-display text-lg font-semibold">{name}</span>
        <span className="font-mono text-[13px] text-muted">{number}</span>
      </figcaption>

      <div data-dark
        className={`relative w-[288px] rounded-[44px] bg-gradient-to-b from-[#1d2c26] to-[#0e1714] p-4 pb-5 shadow-[0_1px_2px_rgb(0_0_0/0.04),0_24px_48px_-24px_rgb(12_18_16/0.55)] transition-[box-shadow] duration-300 ${
          alarm ? "red-alert ring-2 ring-verdict-red ring-offset-4 ring-offset-paper" : highlight ? "ring-2 ring-accent ring-offset-4 ring-offset-paper" : ""
        }`}
      >
        <div className="mx-auto mb-3 h-1.5 w-14 rounded-full bg-night/40" aria-hidden />
        {/* screen */}
        <div className="relative overflow-hidden rounded-[14px] border-4 border-[#0a110e] bg-[#dfe6d3]" data-light>
          <div className="dither absolute inset-0 opacity-70" aria-hidden />
          <div className="relative flex items-center justify-between px-2.5 pt-1.5 font-mono text-[10px] text-ink/70">
            <span>▂▄▆ BL</span>
            <span>{busy ? t.sending : "Ashwas"}</span>
            <span>▮▮▮▯</span>
          </div>
          <div
            ref={screen}
            role="log"
            aria-label={t.messages(label)}
            aria-live="polite"
            tabIndex={0} className="relative flex h-[330px] flex-col gap-1.5 overflow-y-auto px-2 py-2"
          >
            {messages.length === 0 && <p className="m-auto px-4 text-center font-mono text-xs text-ink/60">{t.none}</p>}
            {messages.map((m) => (
              <div key={m.key}><SmsBubble text={m.text} out={m.out} time={m.time} flash={m.channel === "flash"} />{!m.out && <Decision message={m.text} />}</div>
            ))}
          </div>
          <form
            className="relative flex items-center gap-1 border-t border-ink/15 bg-[#d3dcc4] px-2 py-1.5 focus-within:outline-2 focus-within:outline-offset-[-2px] focus-within:outline-primary"
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
          >
            <label className="sr-only" htmlFor={`draft-${number}`}>{t.messageFrom(label)}</label>
            <input
              id={`draft-${number}`}
              ref={input}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={t.placeholder(USSD_CODE)}
              className="min-w-0 flex-1 bg-transparent font-mono text-[12.5px] text-ink placeholder:text-ink/45 focus:outline-none"
            />
            <button type="submit" disabled={busy || !draft.trim()} className="rounded-md bg-ink px-2 py-0.5 font-mono text-[11px] text-paper disabled:opacity-40">
              {t.send}
            </button>
          </form>

          {ussd && (
            <div role="dialog" aria-label={t.ussdMenu} className="absolute inset-0 z-10 flex flex-col bg-[#dfe6d3] p-3 text-ink">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-ink/60">USSD</span>
              <p className="mt-2 flex-1 whitespace-pre-line font-mono text-[14px] leading-snug">{ussd.text}</p>
              {ussd.final ? (
                <button autoFocus onClick={onUssdClose} className="min-h-11 rounded-lg bg-ink font-mono text-sm text-paper">OK</button>
              ) : (
                <form
                  className="flex gap-1.5"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!ussdDraft.trim()) return;
                    onUssd?.(ussdDraft.trim());
                    setUssdDraft("");
                  }}
                >
                  <label className="sr-only" htmlFor={`ussd-${number}`}>{t.ussdReply}</label>
                  <input
                    id={`ussd-${number}`}
                    autoFocus
                    value={ussdDraft}
                    onChange={(e) => setUssdDraft(e.target.value)}
                    className="min-h-11 min-w-0 flex-1 rounded-lg border border-ink/30 bg-white/60 px-2 font-mono text-sm"
                  />
                  <button type="submit" className="min-h-11 rounded-lg bg-ink px-3 font-mono text-sm text-paper">{t.send}</button>
                  <button type="button" onClick={onUssdClose} className="min-h-11 rounded-lg px-2 font-mono text-sm text-ink/70">{t.cancel}</button>
                </form>
              )}
            </div>
          )}

          <AnimatePresence>
            {alarm && (
              <motion.div
                role="alert"
                initial={{ opacity: 0, y: -12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.2 }}
                className="absolute inset-x-0 top-5 z-20 flex items-center gap-2 bg-verdict-red px-3 py-2 font-mono text-[12px] font-bold uppercase tracking-[0.12em] text-paper shadow-[0_8px_18px_-8px_rgb(120_20_20/0.7)]"
              >
                <span className="relative grid size-3 place-items-center" aria-hidden>
                  <span className="blip absolute inset-0 rounded-full bg-white" />
                  <span className="relative size-2 rounded-full bg-white" />
                </span>
                {t.referNow}
              </motion.div>
            )}
          </AnimatePresence>

          <AnimatePresence>
            {flash && (
              <motion.div
                initial={{ opacity: 0, scale: 0.96 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
                role="alertdialog"
                aria-label="Flash SMS"
                className="absolute inset-0 z-10 flex flex-col bg-ink p-4 text-paper"
              >
                <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-accent">Flash SMS</span>
                <p className="mt-3 flex-1 font-mono text-[15px] leading-relaxed">{flash.text}</p>
                <button
                  autoFocus
                  onClick={() => setClosed((c) => new Set(c).add(flash.key))}
                  className="min-h-11 rounded-lg bg-accent font-mono text-sm font-semibold text-ink"
                >
                  OK
                </button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* soft keys + keypad */}
        <div className="mt-4 grid grid-cols-3 gap-2 px-1">
          <button type="button" onClick={() => setDraft((d) => d.slice(0, -1))} className="h-8 rounded-full bg-white/10 font-mono text-[11px] text-paper/80 hover:bg-white/15">
            {t.clear}
          </button>
          <span className="mx-auto h-8 w-12 rounded-full border border-white/15" aria-hidden />
          <button type="button" onClick={send} disabled={busy} className="h-8 rounded-full bg-primary font-mono text-[11px] text-paper hover:brightness-110 disabled:opacity-50">
            {t.send}
          </button>
          {KEYS.map(([k, sub]) => (
            <button
              key={k}
              type="button"
              onClick={() => {
                if (ussd && !ussd.final) setUssdDraft((d) => d + k);
                else {
                  setDraft((d) => d + k);
                  input.current?.focus();
                }
              }}
              className="flex h-9 flex-col items-center justify-center rounded-[14px] bg-gradient-to-b from-[#2b3d35] to-[#1d2a24] text-paper shadow-[inset_0_1px_0_rgb(255_255_255/0.08)] active:translate-y-px"
            >
              <span className="font-mono text-sm leading-none">{k}</span>
              {sub && <span className="font-mono text-[8px] uppercase leading-none text-paper/45">{sub}</span>}
            </button>
          ))}
        </div>
      </div>
    </figure>
  );
}
