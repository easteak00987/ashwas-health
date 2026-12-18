"use client";

import { loadGsap } from "./gsap";
import { useEffect, useRef, useState } from "react";
import { SmsBubble } from "@/components/SmsBubble";
import { VerdictBadge } from "@/components/VerdictBadge";
import { useT } from "@/lib/i18n";
import { useReducedMotion } from "./useReducedMotion";

const RAW = "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa";
const REPLY =
  "Ashwas GALBL: Dr. Nusrat Jahan approve korechen. Druto shash = pneumonia lokkhon. Guideline: amoxicillin. Ei antibiotic doctor er onumoti lagbe. Plan: Napa 7.5 ml (180 mg) 3 bar 3 din; Moxacil 9.5 ml (475 mg) 2 bar 5 din.";


const STEP_COUNT = 5;

function Screen({ step }: { step: number }) {
  return (
    <div className="flex h-full flex-col gap-2 p-3">
      {step < 4 && <SmsBubble out text={RAW} time="09:12" />}
      {step === 1 && (
        <div className="flex flex-wrap gap-1 font-mono text-[11px]">
          {["girl 3 y", "12 kg", "fever 3 d", "102°F", "cough", "RR 48", "Zimax → azithromycin", "Napa → paracetamol"].map((c) => (
            <span key={c} className="rounded bg-ink/10 px-1.5 py-0.5">{c}</span>
          ))}
        </div>
      )}
      {step === 2 && (
        <ul className="grid gap-1 font-mono text-[11px]">
          <li>✓ no danger signs</li>
          <li>✓ RR 48 ≥ 40 at 1–5 y: fast breathing</li>
          <li>✗ azithromycin is not first line</li>
          <li>→ guideline: amoxicillin</li>
          <li className="pt-1"><VerdictBadge verdict="AMBER" size="sm" /></li>
        </ul>
      )}
      {step === 3 && <SmsBubble text={REPLY} time="09:19" />}
      {step === 4 && (
        <>
          <SmsBubble flash text="Kemon achen? Oshudh: amlodipine 1 tab (5 mg). 1 bhalo 2 kharap 3 kheyechi" time="09:00" />
          <SmsBubble out text="2" time="09:04" />
          <p className="mt-auto rounded-lg bg-ink px-2 py-1.5 font-mono text-[11px] text-paper">
            To Karim (son, Dhaka): Rahima jananen matha ghora. Gramer daktar khoj niben.
          </p>
        </>
      )}
    </div>
  );
}

// A sticky phone whose screen is scrubbed by scroll, frame by frame, through the five steps.
export function ScrollStory() {
  const steps = useT().landing.story;
  const reduced = useReducedMotion();
  const root = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  const [step, setStep] = useState(0);

  useEffect(() => {
    if (reduced) return;
    let dead = false;
    let undo = () => {};
    loadGsap().then(({ ScrollTrigger }) => {
      if (dead) return;
      const st = ScrollTrigger.create({
        trigger: root.current,
        start: "top top",
        end: "bottom bottom",
        scrub: true,
        onUpdate: (self) => {
          setStep(Math.min(STEP_COUNT - 1, Math.floor(self.progress * STEP_COUNT)));
          if (bar.current) bar.current.style.transform = `scaleY(${self.progress})`;
        },
      });
      undo = () => st.kill();
    });
    return () => {
      dead = true;
      undo();
    };
  }, [reduced]);

  if (reduced) {
    return (
      <ol className="mx-auto grid max-w-3xl gap-6 px-5">
        {steps.map((s, i) => (
          <li key={s.title} className="grid gap-1">
            <span className="font-mono text-[13px] text-muted">0{i + 1}</span>
            <h3 className="font-display text-2xl font-semibold">{s.title}</h3>
            <p className="text-muted">{s.body}</p>
          </li>
        ))}
      </ol>
    );
  }

  return (
    <div ref={root} className="relative" style={{ height: `${STEP_COUNT * 90}svh` }}>
      <div className="sticky top-0 mx-auto grid h-svh max-w-[1180px] items-center gap-8 px-5 md:grid-cols-[1fr_auto]">
        <ol className="relative grid gap-5 pl-6">
          <div className="absolute inset-y-1 left-0 w-0.5 bg-line" aria-hidden>
            <div ref={bar} className="h-full origin-top bg-primary" style={{ transform: "scaleY(0)" }} />
          </div>
          {steps.map((s, i) => (
            <li key={s.title} aria-current={i === step ? "step" : undefined} className={`transition-opacity duration-300 ${i === step ? "opacity-100" : "opacity-35"} ${i === step ? "" : "max-md:hidden"}`}>
              <span className="font-mono text-[13px] text-muted">0{i + 1}</span>
              <h3 className="font-display text-2xl font-semibold tracking-tight md:text-[32px]">{s.title}</h3>
              <p className={`mt-1 max-w-md text-muted ${i === step ? "" : "md:hidden"}`}>{s.body}</p>
            </li>
          ))}
        </ol>
        <div className="mx-auto w-[260px] rounded-[40px] bg-gradient-to-b from-[#1d2c26] to-[#0e1714] p-3.5 pb-10 shadow-[0_24px_48px_-24px_rgb(12_18_16/0.55)]" aria-hidden>
          <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-night/40" />
          <div className="relative h-[330px] overflow-hidden rounded-[12px] border-4 border-[#0a110e] bg-[#dfe6d3]" data-light>
            <div className="dither absolute inset-0 opacity-70" />
            <div className="relative h-full"><Screen step={step} /></div>
          </div>
        </div>
      </div>
    </div>
  );
}
