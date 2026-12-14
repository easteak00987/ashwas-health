"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { MessageSquare, Siren, Stethoscope, X } from "lucide-react";

export type CaseAlert = { id: number; caseId: number; kind: "red" | "amber" | "answer"; title: string; body: string };

const TONE = {
  red: { ring: "border-verdict-red/60", icon: "bg-verdict-red text-white", Icon: Siren },
  amber: { ring: "border-line", icon: "bg-verdict-amber text-ink", Icon: Stethoscope },
  answer: { ring: "border-line", icon: "bg-primary text-paper", Icon: MessageSquare },
};
export const ALERT_MS = { red: 15000, amber: 9000, answer: 9000 };

/** Case notifications at the top right of the dashboard. A RED case pulses until it times out or is closed. */
export function CaseAlerts({ alerts, onOpen, onClose }: { alerts: CaseAlert[]; onOpen: (caseId: number) => void; onClose: (id: number) => void }) {
  const still = useReducedMotion();
  return (
    <div className="pointer-events-none fixed right-4 top-4 z-[60] grid w-[min(380px,calc(100vw-2rem))] gap-2" aria-live="assertive">
      <AnimatePresence initial={false}>
        {alerts.map((a) => {
          const t = TONE[a.kind];
          return (
            <motion.div
              key={a.id}
              layout
              role="status"
              initial={still ? { opacity: 0 } : { opacity: 0, y: -18, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={still ? { opacity: 0 } : { opacity: 0, x: 40, transition: { duration: 0.18 } }}
              transition={{ type: "spring", stiffness: 420, damping: 32 }}
              className={`pointer-events-auto relative overflow-hidden rounded-[16px] border bg-white/95 shadow-[0_18px_40px_-14px_rgb(12_18_16/0.35)] backdrop-blur ${t.ring} ${a.kind === "red" && !still ? "red-alert" : ""}`}
            >
              <button onClick={() => { onOpen(a.caseId); onClose(a.id); }} className="flex w-full items-start gap-3 whitespace-normal p-3.5 pr-10 text-left">
                <span className="relative mt-0.5 grid size-9 shrink-0 place-items-center">
                  {a.kind === "red" && !still && <><span className="blip absolute inset-0 rounded-full bg-verdict-red" /><span className="blip absolute inset-0 rounded-full bg-verdict-red [animation-delay:0.6s]" /></>}
                  <span className={`relative grid size-9 place-items-center rounded-full ${t.icon}`}><t.Icon className="size-4" aria-hidden /></span>
                </span>
                <span className="min-w-0">
                  <span className={`block text-[14px] font-semibold ${a.kind === "red" ? "text-verdict-red-strong" : ""}`}>{a.title}</span>
                  <span className="block text-[13px] leading-snug text-muted">{a.body}</span>
                  <span className="mt-1 block text-[12px] font-medium text-primary">Open case</span>
                </span>
              </button>
              <button onClick={() => onClose(a.id)} aria-label="Dismiss" className="absolute right-1.5 top-1.5 grid size-8 place-items-center rounded-full text-muted hover:bg-line/60 hover:text-ink">
                <X className="size-4" aria-hidden />
              </button>
              {!still && (
                <motion.span
                  aria-hidden
                  className={`absolute bottom-0 left-0 h-[3px] w-full origin-left ${a.kind === "red" ? "bg-verdict-red" : "bg-primary/60"}`}
                  initial={{ scaleX: 1 }}
                  animate={{ scaleX: 0 }}
                  transition={{ duration: ALERT_MS[a.kind] / 1000, ease: "linear" }}
                />
              )}
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}
