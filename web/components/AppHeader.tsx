"use client";

import { motion, useReducedMotion } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useStatus } from "@/lib/status";

const NAV = [
  { href: "/doctor", label: "Ashwas Doctor" },
  { href: "/vd", label: "Village doctor" },
  { href: "/try", label: "Try it" },
  { href: "/family", label: "Family view" },
  { href: "/patient", label: "Patient" },
];

/** `waiting`: AMBER cases waiting for review, shown to signed-in doctors in the sticky header. */
export function AppHeader({ waiting }: { waiting?: number }) {
  const path = usePathname();
  const { status, down } = useStatus();
  const still = useReducedMotion();
  const [hover, setHover] = useState<string | null>(null);
  const current = NAV.find((n) => path.startsWith(n.href))?.href;
  const pill = hover ?? current;

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-paper/90 backdrop-blur">
      <div className="mx-auto flex max-w-[1240px] flex-wrap items-center gap-x-6 gap-y-2 px-5 py-3">
        <Link href="/" className="font-display text-lg font-bold tracking-tight">
          Ashwas<span lang="bn" className="ml-1.5 font-bangla text-sm font-normal text-muted">আশ্বাস</span>
        </Link>
        <nav
          aria-label="App"
          onMouseLeave={() => setHover(null)}
          onBlur={() => setHover(null)}
          className="-ml-3 flex max-w-[calc(100%+0.75rem)] gap-1 overflow-x-auto text-sm [scrollbar-width:none]"
        >
          {NAV.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              aria-current={n.href === current ? "page" : undefined}
              onMouseEnter={() => setHover(n.href)}
              onFocus={() => setHover(n.href)}
              className="relative isolate whitespace-nowrap rounded-lg px-3 py-1.5 text-muted transition-colors duration-150 hover:text-ink aria-[current=page]:font-medium aria-[current=page]:text-ink"
            >
              {/* The highlight glides to the link under the pointer and back to the current page. */}
              {pill === n.href && (
                <motion.span
                  layoutId="app-nav-pill"
                  className="absolute inset-0 -z-10 rounded-lg bg-primary-soft"
                  transition={still ? { duration: 0 } : { type: "spring", stiffness: 520, damping: 40 }}
                  aria-hidden
                />
              )}
              {n.label}
            </Link>
          ))}
        </nav>
        {!!waiting && (
          <span className="whitespace-nowrap rounded-full bg-verdict-amber/15 px-3 py-1 text-sm font-medium text-ink">
            AMBER: {waiting} waiting for review
          </span>
        )}
        <div className="ml-auto flex items-center gap-2 font-mono text-[13px]">
          <ThemeToggle />
          {down && <span className="rounded-full bg-verdict-red/10 px-2 py-1 text-verdict-red-strong">Ashwas is not reachable right now</span>}
          {status && (
            <>
              <span
                className="rounded-full border border-line px-2 py-1"
                title={status.ai === "live" ? `${status.ai_provider} · ${status.ai_model}` : "No LLM key set: rule-based extractor and template replies"}
              >
                AI: {status.ai}
              </span>
              <span className="rounded-full border border-line px-2 py-1">Applink: {status.applink}</span>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
