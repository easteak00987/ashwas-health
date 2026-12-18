"use client";

import { Moon, Sun } from "lucide-react";
import { useSyncExternalStore } from "react";
import { useT } from "@/lib/i18n";

const watch = (onChange: () => void) => {
  const o = new MutationObserver(onChange);
  o.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  return () => o.disconnect();
};

const INK_MS = 1400;
const POINTS = 200;
const STEPS = 36;

/**
 * Keyframes for an ink blot spreading from (x, y): a polygon whose edge wanders with layered waves and a few
 * faster tendrils, eased out (fast start, slow settle). The last frame covers the whole screen.
 * Idea and easing after Codemure's Ink Bleed theme changer (MIT, github.com/codemure-official/ink-bleed-theme-changer),
 * redone as a clip-path so it needs no page capture or WebGL.
 */
function inkFrames(x: number, y: number): string[] {
  const far = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  const waves = [3, 5, 8, 13, 21, 34, 55].map((k, i) => ({ k, amp: [0.16, 0.11, 0.07, 0.045, 0.03, 0.018, 0.01][i], phase: Math.random() * 6.28, drift: (Math.random() - 0.5) * 2 }));
  const tendrils = Array.from({ length: 5 }, () => ({ at: Math.random() * 6.28, width: 0.12 + Math.random() * 0.18, reach: 0.25 + Math.random() * 0.35 }));
  const wobble = waves.reduce((sum, w) => sum + w.amp, 0);
  const frames: string[] = [];
  for (let s = 0; s <= STEPS; s++) {
    const t = s / STEPS;
    const eased = 1 - (1 - t) ** 3;
    // The edge's dips must still clear the farthest corner at the end.
    const base = eased * far * (1 + wobble) * 1.05;
    // Tendrils lead early, then the main body catches up.
    const lead = Math.sin(Math.PI * Math.min(1, t * 1.4)) * (1 - t);
    const pts: string[] = [];
    for (let i = 0; i < POINTS; i++) {
      const a = (i / POINTS) * Math.PI * 2;
      let edge = 1;
      for (const w of waves) edge += w.amp * Math.sin(w.k * a + w.phase + w.drift * t * 3);
      for (const d of tendrils) {
        const off = Math.atan2(Math.sin(a - d.at), Math.cos(a - d.at));
        edge += d.reach * lead * Math.exp(-((off / d.width) ** 2));
      }
      const rad = Math.max(0, base * edge);
      pts.push(`${(x + Math.cos(a) * rad).toFixed(1)}px ${(y + Math.sin(a) * rad).toFixed(1)}px`);
    }
    frames.push(`polygon(${pts.join(",")})`);
  }
  return frames;
}

/** Light/dark switch. The new theme bleeds out from the button like ink; instant with reduced motion. */
export function ThemeToggle({ className = "border-line text-muted hover:border-primary hover:text-ink" }: { className?: string }) {
  const dark = useSyncExternalStore(watch, () => document.documentElement.classList.contains("dark"), () => null);
  const t = useT().header;

  function apply(next: boolean) {
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("theme", next ? "dark" : "light");
    } catch {}
  }

  function toggle(e: React.MouseEvent<HTMLButtonElement>) {
    const next = !dark;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (still || !document.startViewTransition) return apply(next);
    const r = e.currentTarget.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const frames = inkFrames(x, y);
    document.startViewTransition(() => apply(next)).ready.then(() =>
      document.documentElement.animate({ clipPath: frames }, { duration: INK_MS, easing: "linear", pseudoElement: "::view-transition-new(root)" }),
    );
  }

  if (dark === null) return <span className="size-9" aria-hidden />;
  return (
    <button
      type="button"
      onClick={toggle}
      aria-pressed={dark}
      aria-label={t.darkMode}
      title={dark ? t.toLight : t.toDark}
      className={`grid size-9 place-items-center rounded-full border transition-colors duration-150 ${className}`}
    >
      {dark ? <Sun className="size-4" aria-hidden /> : <Moon className="size-4" aria-hidden />}
    </button>
  );
}
