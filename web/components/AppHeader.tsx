"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Status } from "@/lib/api";

const NAV = [
  { href: "/doctor", label: "Ashwas Doctor" },
  { href: "/phone", label: "Phone simulator" },
  { href: "/family", label: "Family view" },
];

export function AppHeader() {
  const path = usePathname();
  const [status, setStatus] = useState<Status | null>(null);
  const [down, setDown] = useState(false);

  useEffect(() => {
    api<Status>("/status").then(setStatus, () => setDown(true));
  }, []);

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-paper/90 backdrop-blur">
      <div className="mx-auto flex max-w-[1240px] flex-wrap items-center gap-x-6 gap-y-2 px-5 py-3">
        <Link href="/" className="font-display text-lg font-bold tracking-tight">
          Ashwas<span className="ml-1.5 font-bangla text-sm font-normal text-muted">আশ্বাস</span>
        </Link>
        <nav aria-label="App" className="flex gap-1 text-sm">
          {NAV.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              aria-current={path.startsWith(n.href) ? "page" : undefined}
              className="rounded-lg px-3 py-1.5 text-muted hover:bg-primary-soft hover:text-ink aria-[current=page]:bg-primary-soft aria-[current=page]:font-medium aria-[current=page]:text-ink"
            >
              {n.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2 font-mono text-[11px]">
          {down && <span className="rounded-full bg-verdict-red/10 px-2 py-1 text-verdict-red">Backend offline: run npm run dev</span>}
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
