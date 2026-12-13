import type { Metadata } from "next";
import Link from "next/link";
import { PageFade } from "@/components/PageFade";

export const metadata: Metadata = { title: "Page not found", robots: { index: false } };

// A pulse runs, slows, flattens, and the flat line writes "404". Hovering or focusing the link brings the pulse back.
const LINE =
  "M0 100 H40 l8 -6 l8 6 h8 l5 10 l9 -62 l9 70 l7 -18 H120 l8 -5 l8 5 h8 l5 8 l9 -40 l9 46 l7 -14 H200 l6 -3 l6 3 h6 l4 4 l6 -14 l6 16 l4 -6 " +
  "H330 V40 L305 80 H345 M330 80 V100 H380 a12 30 0 1 1 0 -60 a12 30 0 1 1 0 60 H437 V40 L412 80 H452 M437 80 V100 H600";
const TAIL = "M470 100 H500 l8 -6 l8 6 h8 l5 10 l9 -62 l9 70 l7 -18 H600";

export default function NotFound() {
  return (
    <PageFade>
      <main id="main" className="ecg relative grid min-h-svh flex-1 place-items-center overflow-hidden bg-night px-5 py-16 text-paper">
        <div className="dither-dark pointer-events-none absolute inset-0 opacity-60" aria-hidden />
        <div className="relative w-full max-w-2xl text-center">
          <svg viewBox="0 0 600 150" className="mx-auto w-full" role="img" aria-label="404">
            <path d={LINE} pathLength={1} className="ecg-line" fill="none" stroke="var(--color-accent)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
            <path d={TAIL} pathLength={1} className="ecg-tail" fill="none" stroke="var(--color-accent)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <h1 className="mt-8 font-display text-[32px] font-bold tracking-[-0.02em] sm:text-5xl">
            This page <em className="font-serif font-normal">isn&apos;t here.</em>
          </h1>
          <p className="mx-auto mt-4 max-w-md text-paper/75">The link may be old, or the address mistyped. Referral links stop working after 72 hours.</p>
          <Link href="/" className="mt-8 inline-flex min-h-12 items-center whitespace-nowrap rounded-[10px] bg-accent px-5 font-semibold text-ink hover:brightness-95">
            Back to the homepage
          </Link>
        </div>
      </main>
    </PageFade>
  );
}
