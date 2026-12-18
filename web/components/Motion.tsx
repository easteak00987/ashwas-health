"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";

const EASE = [0.22, 1, 0.36, 1] as const;

/** A number whose digits roll to the new value, like an odometer. Static when reduced motion is on. */
export function Odometer({ value }: { value: number }) {
  const still = useReducedMotion();
  return (
    <span className="inline-flex tabular-nums" aria-label={String(value)}>
      {String(value).split("").map((d, i, all) => (
        <span key={all.length - i} aria-hidden className="relative inline-block h-[1.15em] w-[0.62em] overflow-hidden align-bottom">
          <AnimatePresence initial={false} mode="popLayout">
            <motion.span
              key={d}
              className="absolute inset-0 text-center"
              initial={still ? false : { y: "100%" }}
              animate={{ y: 0 }}
              exit={still ? undefined : { y: "-100%" }}
              transition={{ duration: 0.45, ease: EASE }}
            >
              {d}
            </motion.span>
          </AnimatePresence>
        </span>
      ))}
    </span>
  );
}

/** A tick that draws itself once, for a dose just marked taken. */
export function DrawnCheck({ className = "size-4" }: { className?: string }) {
  const still = useReducedMotion();
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden>
      <motion.path d="M5 12.5l4.5 4.5L19 7.5" initial={still ? false : { pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.35, ease: EASE, delay: 0.05 }} />
    </svg>
  );
}
