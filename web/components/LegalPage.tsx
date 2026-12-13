import Link from "next/link";
import { Analytics } from "./Analytics";
import { PageFade } from "./PageFade";

/** Shared frame for /privacy, /terms and /contact: plain, readable, on paper. */
export function LegalPage({ title, updated, children }: { title: string; updated: string; children: React.ReactNode }) {
  return (
    <PageFade>
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-[760px] items-center px-5 py-4">
          <Link href="/" className="font-display text-lg font-bold tracking-tight">
            Ashwas<span lang="bn" className="ml-1.5 font-bangla text-sm font-normal text-muted">আশ্বাস</span>
          </Link>
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-[760px] flex-1 px-5 py-12">
        <h1 className="font-display text-4xl font-bold tracking-[-0.02em]">{title}</h1>
        <p className="mt-2 text-sm text-muted">Last updated {updated}</p>
        <div className="legal mt-8 grid gap-4 text-[17px] leading-relaxed [overflow-wrap:anywhere]">{children}</div>
      </main>
      <footer className="border-t border-line px-5 py-6 text-center text-sm text-muted">
        <nav aria-label="Legal" className="flex flex-wrap justify-center gap-x-5 gap-y-2">
          <Link href="/privacy" className="hover:text-ink">Privacy</Link>
          <Link href="/terms" className="hover:text-ink">Terms</Link>
          <Link href="/contact" className="hover:text-ink">Contact</Link>
        </nav>
      </footer>
      <Analytics />
    </PageFade>
  );
}
