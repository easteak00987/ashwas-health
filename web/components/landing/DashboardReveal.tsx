"use client";

import { loadGsap } from "./gsap";
import { Check } from "lucide-react";
import { useEffect, useRef } from "react";
import { VerdictBadge } from "@/components/VerdictBadge";
import { useReducedMotion } from "./useReducedMotion";

const QUEUE = [
  { v: "RED" as const, label: "Referred", who: "2 y · male", what: "convulsions, unable to drink" },
  { v: "AMBER" as const, label: "Needs review", who: "3 y · female · 12 kg", what: "fever, cough, fast breathing", on: true },
  { v: "AMBER" as const, label: "Needs review", who: "35 y · male", what: "fever: Napa + Ace, same medicine twice" },
  { v: "GREEN" as const, label: "Sent", who: "3 y · male · 14 kg", what: "fever, paracetamol dose correct" },
];

// A small card of the doctor dashboard that grows to full width as it scrolls into view (clip-path).
export function DashboardReveal() {
  const reduced = useReducedMotion();
  const card = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (reduced) return;
    const el = card.current;
    let dead = false;
    let undo = () => {};
    loadGsap().then(({ gsap }) => {
      if (dead) return;
      const tween = gsap.fromTo(
        el,
        { clipPath: "inset(14% 26% 14% 26% round 28px)" },
        {
          clipPath: "inset(0% 0% 0% 0% round 20px)", ease: "none",
          scrollTrigger: { trigger: el, start: "top 85%", end: "top 15%", scrub: true },
        },
      );
      undo = () => {
        tween.scrollTrigger?.kill();
        tween.kill();
        gsap.set(el, { clearProps: "clipPath" }); // the reduced-motion flag can arrive after the first run
      };
    });
    return () => {
      dead = true;
      undo();
    };
  }, [reduced]);

  return (
    <div ref={card} className="overflow-hidden rounded-[20px] border border-line bg-white shadow-[0_1px_2px_rgb(0_0_0/0.04)]" aria-label="Ashwas Doctor dashboard preview" role="img">
      <div className="flex items-center gap-3 border-b border-line px-5 py-3 text-sm">
        <span className="font-display font-bold">Ashwas Doctor</span>
        <span className="rounded-lg bg-primary-soft px-2.5 py-1">Review queue (2)</span>
        <span className="text-muted max-sm:hidden">Kemon Achen</span>
        <span className="text-muted max-sm:hidden">Audit log</span>
        <span className="ml-auto text-right text-[13px] leading-tight">
          <span className="block font-medium">Dr. Nusrat Jahan</span>
        </span>
      </div>
      <div className="grid gap-4 bg-paper p-4 md:grid-cols-[300px_1fr]">
        <ul className="grid content-start gap-2">
          {QUEUE.map((q) => (
            <li key={q.who} className={`rounded-[12px] border bg-white p-3 ${q.on ? "border-primary ring-1 ring-primary" : "border-line"}`}>
              <VerdictBadge verdict={q.v} size="sm" label={q.label} />
              <p className="mt-1 text-sm font-medium">{q.who}</p>
              <p className="truncate text-[13px] text-muted">{q.what}</p>
            </li>
          ))}
        </ul>
        <div className="rounded-[14px] border border-line bg-white p-5 max-md:hidden">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="font-mono text-[13px] text-muted">Case GALBL · from Rafiq Mia, Kumarpur</p>
              <p className="font-display text-2xl font-semibold">3 y · female · 12 kg</p>
            </div>
            <VerdictBadge verdict="AMBER" label="Needs your review" />
          </div>
          <p className="mt-4 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">Rule that fired</p>
          <p className="mt-1">Child with fast breathing (pneumonia sign); guideline first-line is amoxicillin, another antibiotic was planned</p>
          <p className="text-[13px] text-muted">Guideline: WHO IMCI: fast breathing = pneumonia; give oral amoxicillin 5 days</p>
          <p className="mt-4 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">Plan the rules allow</p>
          <p className="font-mono text-[13px]">Napa 7.5 ml (180 mg) 3 bar 3 din</p>
          <p className="font-mono text-[13px]">Moxacil 9.5 ml (475 mg) 2 bar 5 din</p>
          <span className="mt-5 inline-flex min-h-11 items-center gap-1.5 rounded-[10px] bg-primary px-4 font-medium text-paper">
            <Check className="size-4" aria-hidden /> Approve and send
          </span>
        </div>
      </div>
    </div>
  );
}
