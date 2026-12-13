"use client";

import { motion, useMotionValue, useSpring, useTransform } from "motion/react";
import { useReducedMotion } from "./useReducedMotion";
import { USSD_CODE } from "@/lib/status";

// The one 3D spot on the page: a button phone that tilts toward the pointer, showing the Kemon Achen USSD menu.
export function TiltPhone() {
  const reduced = useReducedMotion();
  const mx = useMotionValue(0), my = useMotionValue(0);
  const spring = { stiffness: 170, damping: 26 };
  const rotY = useSpring(useTransform(mx, [-0.5, 0.5], [-16, 16]), spring);
  const rotX = useSpring(useTransform(my, [-0.5, 0.5], [12, -12]), spring);

  return (
    <div
      className="grid place-items-center py-6"
      style={{ perspective: 900 }}
      onPointerMove={(e) => {
        if (reduced) return;
        const r = e.currentTarget.getBoundingClientRect();
        mx.set((e.clientX - r.left) / r.width - 0.5);
        my.set((e.clientY - r.top) / r.height - 0.5);
      }}
      onPointerLeave={() => {
        mx.set(0);
        my.set(0);
      }}
    >
      <motion.div
        style={{ rotateX: reduced ? 0 : rotX, rotateY: reduced ? -8 : rotY, transformStyle: "preserve-3d" }}
        className="w-[240px] rounded-[40px] bg-gradient-to-b from-[#1d2c26] to-[#0e1714] p-3.5 pb-6 shadow-[0_40px_60px_-30px_rgb(12_18_16/0.7)]"
        aria-hidden
      >
        <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-night/40" />
        <div className="relative h-[230px] overflow-hidden rounded-[12px] border-4 border-[#0a110e] bg-[#dfe6d3]" style={{ transform: "translateZ(18px)" }}>
          <div className="dither absolute inset-0 opacity-70" />
          <div className="relative p-3 font-mono text-[13px] leading-relaxed text-ink">
            <p className="text-[10px] uppercase tracking-[0.2em] text-ink/60">USSD {USSD_CODE}</p>
            <p className="mt-2">Ashwas Kemon Achen</p>
            <p>1 Reading (BP/Sugar)</p>
            <p>2 Amar oshudh</p>
            <p>3 Kemon achen</p>
            <p className="mt-3 border-t border-ink/20 pt-2">&gt; 1_</p>
          </div>
        </div>
        <div className="mt-4 grid grid-cols-3 gap-2 px-1" style={{ transform: "translateZ(8px)" }}>
          {"123456789*0#".split("").map((k) => (
            <span key={k} className="grid h-8 place-items-center rounded-[12px] bg-gradient-to-b from-[#2b3d35] to-[#1d2a24] font-mono text-sm text-paper">{k}</span>
          ))}
        </div>
      </motion.div>
    </div>
  );
}
