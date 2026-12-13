"use client";

import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { useReducedMotion } from "./useReducedMotion";

const GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ?!";

// Station-board headline: each tile flips through letters, left to right, then settles on the real text.
export function SplitFlap({ text }: { text: string }) {
  const reduced = useReducedMotion();
  const [chars, setChars] = useState(text.split(""));

  useEffect(() => {
    if (reduced) return;
    const flips = text.split("").map((c, i) => (c === " " ? 0 : 5 + i * 2));
    let tick = 0;
    const id = setInterval(() => {
      tick++;
      setChars(text.split("").map((c, i) => (tick >= flips[i] ? c : GLYPHS[Math.floor(Math.random() * GLYPHS.length)])));
      if (tick >= Math.max(...flips)) clearInterval(id);
    }, 70);
    return () => clearInterval(id);
  }, [text, reduced]);

  const shown = reduced ? text.split("") : chars;
  const words: number[][] = [[]]; // letter indexes per word, so a word never breaks across lines
  text.split("").forEach((c, i) => (c === " " ? words.push([]) : words[words.length - 1].push(i)));

  return (
    <span role="img" aria-label={text} className="inline-flex flex-wrap gap-x-3 gap-y-1.5 sm:gap-x-5" style={{ perspective: 600 }}>
      {words.filter((w) => w.length).map((w) => (
        <span key={w[0]} className="inline-flex gap-1 sm:gap-1.5">
          {w.map((i) => (
            <span
              key={i}
              aria-hidden
              className="relative grid h-[1.45em] w-[1.05em] place-items-center overflow-hidden rounded-[6px] bg-[#1b2723] font-mono font-semibold text-paper shadow-[inset_0_1px_0_rgb(255_255_255/0.06),0_2px_0_rgb(12_18_16/0.4)]"
            >
              <motion.span
                key={shown[i]}
                initial={reduced ? false : { rotateX: -80, opacity: 0.4 }}
                animate={{ rotateX: 0, opacity: 1 }}
                transition={{ duration: 0.07, ease: "easeOut" }}
                className={text[i] === "?" ? "text-accent" : ""}
              >
                {shown[i]}
              </motion.span>
              <span className="absolute inset-x-0 top-1/2 h-px bg-night/50" />
            </span>
          ))}
        </span>
      ))}
    </span>
  );
}
