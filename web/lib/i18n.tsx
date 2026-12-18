"use client";

import { useSyncExternalStore } from "react";
import { bn, en, type Dict } from "@/lib/dict";

export type Lang = "en" | "bn";

// The language lives on <html lang>, set before first paint from localStorage (or the browser language on a
// first visit) by the script in app/layout.tsx. Switching re-renders in place, so form fields keep what was typed.
const watch = (onChange: () => void) => {
  const o = new MutationObserver(onChange);
  o.observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
  return () => o.disconnect();
};
const read = (): Lang => (document.documentElement.lang === "bn" ? "bn" : "en");

export function useLang(): Lang {
  return useSyncExternalStore(watch, read, () => "en");
}

export function useT(): Dict {
  return useLang() === "bn" ? bn : en;
}

export function setLang(lang: Lang) {
  document.documentElement.lang = lang;
  try {
    localStorage.setItem("lang", lang);
  } catch {}
}

/** "০১৭…" typed on a Bengali keyboard is "017…": numbers in forms are kept in English digits. */
export const asciiDigits = (s: string) => s.replace(/[০-৯]/g, (d) => String(d.charCodeAt(0) - 0x09e6));

/** বাংলা / English switch. Shows the language it switches to, written in that language. */
export function LangToggle({ className = "border-line text-muted hover:border-primary hover:text-ink" }: { className?: string }) {
  const lang = useSyncExternalStore(watch, read, () => null);
  if (lang === null) return <span className="h-9 w-[68px]" aria-hidden />;
  const next: Lang = lang === "bn" ? "en" : "bn";
  return (
    <button
      type="button"
      onClick={() => setLang(next)}
      lang={next}
      aria-label={next === "bn" ? "বাংলায় দেখুন" : "View in English"}
      className={`inline-flex h-9 min-w-[68px] items-center justify-center rounded-full border px-3 text-[13px] transition-colors duration-150 ${className}`}
    >
      {next === "bn" ? "বাংলা" : "English"}
    </button>
  );
}
