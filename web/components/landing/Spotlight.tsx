"use client";

import { useT } from "@/lib/i18n";
import { Eye } from "lucide-react";
import { useRef, useState } from "react";

// Messy SMS on top; the cursor's circle reveals what Ashwas extracts underneath. A button reveals it all.
export function Spotlight() {
  const t = useT().landing.spotlight;
  const box = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState<{ x: number; y: number } | null>(null);
  const [all, setAll] = useState(false);

  const mask = all ? "none" : at ? `radial-gradient(circle 150px at ${at.x}px ${at.y}px, #000 97%, transparent 100%)` : "radial-gradient(circle 0px at 0 0, #000, transparent)";

  return (
    <div className="grid gap-3">
      <div
        ref={box}
        onPointerMove={(e) => {
          const r = box.current!.getBoundingClientRect();
          setAt({ x: e.clientX - r.left, y: e.clientY - r.top });
        }}
        onPointerLeave={() => setAt(null)}
        className="relative h-[300px] cursor-crosshair overflow-hidden rounded-[20px] border border-line bg-white sm:h-[260px]"
      >
        <div className="absolute inset-0 grid content-center p-6 sm:p-10">
          <p className="font-mono text-xl leading-relaxed text-ink/80 sm:text-[32px]">
            mohila 68 matha ghora matha betha BP 170/100 dibo amlodipine 5mg
          </p>
        </div>
        <div aria-hidden={!all} className="absolute inset-0 grid content-center bg-primary p-6 text-paper sm:p-10" style={{ WebkitMaskImage: mask, maskImage: mask }}>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-2 font-mono text-sm sm:grid-cols-3 sm:text-base">
            {[["sex", "female"], ["age", "68 years"], ["symptoms", "dizziness, headache"], ["BP", "170 / 100"], ["planned", "amlodipine 5 mg"], ["new long-term drug", "yes → doctor review"]].map(([k, v]) => (
              <div key={k}>
                <dt className="text-[13px] uppercase tracking-wider text-accent">{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
      <button onClick={() => setAll((a) => !a)} aria-pressed={all} className="inline-flex whitespace-nowrap min-h-11 items-center gap-1.5 justify-self-start rounded-[10px] border border-line px-4 text-sm hover:border-primary">
        <Eye className="size-4" aria-hidden /> {all ? t.showSms : t.showReads}
      </button>
    </div>
  );
}
