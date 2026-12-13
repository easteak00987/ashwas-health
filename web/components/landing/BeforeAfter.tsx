"use client";

import { ChevronsLeftRight } from "lucide-react";
import { useRef, useState } from "react";
import { VerdictBadge } from "@/components/VerdictBadge";

const RAW = "meye 3 bochor 12kg jor 3 din 102 khashi nishshash 48 dibo zimax syp + napa";

function Field({ k, v, warn }: { k: string; v: string; warn?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-line py-2 last:border-0">
      <dt className="text-sm text-muted">{k}</dt>
      <dd className={`text-right font-medium ${warn ? "text-ink underline decoration-verdict-amber decoration-2 underline-offset-4" : ""}`}>{v}</dd>
    </div>
  );
}

// Drag the divider: the messy SMS on the left becomes the structured case Ashwas works with on the right.
export function BeforeAfter() {
  const [pos, setPos] = useState(50);
  const box = useRef<HTMLDivElement>(null);
  const dragging = useRef(false);

  const move = (clientX: number) => {
    const r = box.current!.getBoundingClientRect();
    setPos(Math.min(100, Math.max(0, ((clientX - r.left) / r.width) * 100)));
  };

  return (
    <div
      ref={box}
      className="relative isolate h-[560px] select-none overflow-hidden rounded-[20px] border border-line bg-white sm:h-[480px]"
      onPointerMove={(e) => dragging.current && move(e.clientX)}
      onPointerUp={() => (dragging.current = false)}
      onPointerLeave={() => (dragging.current = false)}
    >
      {/* after: the structured case */}
      <div className="absolute inset-0 grid content-center p-6 sm:p-10">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-[13px] font-semibold uppercase tracking-[0.14em] text-muted">What Ashwas reads</p>
          <VerdictBadge verdict="AMBER" />
        </div>
        <dl className="mt-3 grid gap-x-10 sm:grid-cols-2">
          <Field k="Patient" v="Girl, 3 years, 12 kg" />
          <Field k="Symptoms" v="Fever 3 days (102°F), cough" />
          <Field k="Breathing" v="48 / min: fast for age" warn />
          <Field k="Zimax syrup" v="azithromycin" />
          <Field k="Napa" v="paracetamol" />
          <Field k="Rule" v="Guideline first line: amoxicillin" warn />
        </dl>
        <p className="mt-4 text-sm text-muted">An MBBS doctor approves the correction before the reply goes out.</p>
      </div>

      {/* before: the SMS as it arrives */}
      <div className="absolute inset-0 z-10 bg-ink" style={{ clipPath: `inset(0 ${100 - pos}% 0 0)` }}>
        <div className="dither-dark absolute inset-0" aria-hidden />
        <div className="relative grid h-full max-w-3xl content-center gap-4 p-6 sm:p-10">
          <p className="text-[13px] font-semibold uppercase tracking-[0.14em] text-accent">SMS from a village doctor</p>
          <p className="font-mono text-xl leading-relaxed text-paper sm:text-2xl">{RAW}</p>
          <p lang="bn" className="font-bangla text-lg text-paper/70">মেয়ে ৪ বছর ১৫ কেজি জ্বর ২ দিন ১০১ দিবো নাপা সিরাপ ৭ মিলি ৩ বার</p>
          <p className="text-sm text-paper/60">Banglish or Bangla, typed on any phone.</p>
        </div>
      </div>

      {/* divider */}
      <div
        role="slider"
        tabIndex={0}
        aria-label="Compare the raw SMS with the structured case"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(pos)}
        onPointerDown={(e) => {
          dragging.current = true;
          e.currentTarget.setPointerCapture(e.pointerId);
          move(e.clientX);
        }}
        onPointerMove={(e) => dragging.current && move(e.clientX)}
        onPointerUp={() => (dragging.current = false)}
        onKeyDown={(e) => {
          if (e.key === "ArrowLeft") setPos((p) => Math.max(0, p - 5));
          if (e.key === "ArrowRight") setPos((p) => Math.min(100, p + 5));
        }}
        className="absolute inset-y-0 z-20 -ml-6 flex w-12 cursor-ew-resize touch-none justify-center"
        style={{ left: `${pos}%` }}
      >
        <span className="w-0.5 bg-accent" />
        <span className="absolute top-1/2 grid size-11 -translate-y-1/2 place-items-center rounded-full bg-accent text-ink shadow-[0_8px_20px_-6px_color-mix(in_srgb,var(--color-accent)_40%,var(--color-night))]">
          <ChevronsLeftRight className="size-5" aria-hidden />
        </span>
      </div>
    </div>
  );
}
