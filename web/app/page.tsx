"use client";

import { ArrowRight, Check, Plus, X } from "lucide-react";
import Link from "next/link";
import { BeforeAfter } from "@/components/landing/BeforeAfter";
import { DashboardReveal } from "@/components/landing/DashboardReveal";
import { ParticleMap } from "@/components/landing/ParticleMap";
import { ScrollStory } from "@/components/landing/ScrollStory";
import { SmoothScroll } from "@/components/landing/SmoothScroll";
import { SplitFlap } from "@/components/landing/SplitFlap";
import { Spotlight } from "@/components/landing/Spotlight";
import { TiltPhone } from "@/components/landing/TiltPhone";
import { Analytics } from "@/components/Analytics";
import { PageFade } from "@/components/PageFade";
import { ThemeToggle } from "@/components/ThemeToggle";
import { VerdictBadge } from "@/components/VerdictBadge";
import { LangToggle, useT } from "@/lib/i18n";

function Eyebrow({ children, dark }: { children: React.ReactNode; dark?: boolean }) {
  return <p className={`text-[13px] font-semibold uppercase tracking-[0.16em] ${dark ? "text-accent" : "text-primary"}`}>{children}</p>;
}

export default function Home() {
  const dict = useT();
  const t = dict.landing;
  return (
    <PageFade>
      <SmoothScroll />
      <a href="#main" className="sr-only z-50 rounded-lg bg-accent px-4 py-2 text-ink focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        {dict.common.skip}
      </a>
      <header data-dark className="absolute inset-x-0 top-0 z-30">
        <nav aria-label="Main" className="mx-auto flex max-w-[1180px] items-center gap-6 px-5 py-5 text-sm text-paper/80">
          <Link href="/" className="font-display text-lg font-bold tracking-tight text-paper">
            Ashwas<span lang="bn" className="ml-1.5 font-bangla text-sm font-normal text-paper/60">আশ্বাস</span>
          </Link>
          <a href="#how" className="whitespace-nowrap hover:text-paper max-md:hidden">{t.nav.how}</a>
          <a href="#ai" className="whitespace-nowrap hover:text-paper max-md:hidden">{t.nav.ai}</a>
          <a href="#applink" className="hover:text-paper max-md:hidden">{t.nav.applink}</a>
          <Link href="/doctor" className="ml-auto whitespace-nowrap hover:text-paper max-sm:hidden">{dict.header.nav.doctor}</Link>
          <LangToggle className="border-paper/25 text-paper/80 hover:border-paper/60 hover:text-paper max-sm:ml-auto" />
          <ThemeToggle className="border-paper/25 text-paper/80 hover:border-paper/60 hover:text-paper" />
        </nav>
      </header>

      <main id="main" className="landing">
        {/* 1. Hero: split-flap */}
        <section className="hero-shrink relative overflow-hidden bg-night text-paper">
          <div className="dither-dark parallax pointer-events-none absolute inset-x-0 -top-[18svh] bottom-0" aria-hidden />
          <div className="relative mx-auto grid min-h-svh max-w-[1180px] content-center gap-8 px-5 pb-16 pt-28">
            <div className="text-[32px] sm:text-[48px] lg:text-[72px]">
              <SplitFlap text="KEMON ACHEN?" />
            </div>
            <h1 className="max-w-4xl font-display text-[44px] font-bold leading-[1.02] tracking-[-0.02em] sm:text-[72px]">
              {t.heroTitle}
            </h1>
            <p className="max-w-2xl text-lg leading-relaxed text-paper/75 sm:text-xl">
              {t.heroText}
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <Link href="/try" className="inline-flex whitespace-nowrap min-h-12 items-center gap-2 rounded-[10px] bg-accent px-5 font-semibold text-ink hover:brightness-95">
                {t.tryCta} <ArrowRight className="size-4" aria-hidden />
              </Link>
              <Link href="/doctor" className="inline-flex whitespace-nowrap min-h-12 items-center rounded-[10px] border border-paper/25 px-5 text-paper hover:border-paper/60">
                {t.doctorCta}
              </Link>
            </div>
            <p className="text-paper/60">
              <em className="font-serif text-lg">Doctor er ashwas, poribarer ashwas.</em>
              <span lang="bn" className="ml-2 font-bangla">ডাক্তারের আশ্বাস, পরিবারের আশ্বাস।</span>
            </p>
          </div>
        </section>

        {/* 2. Before / after */}
        <section className="mx-auto max-w-[1180px] px-5 py-24 sm:py-32">
          <div className="mb-10 max-w-3xl">
            <Eyebrow>Ashwas Check</Eyebrow>
            <h2 className="mt-3 font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
              {t.checkTitle}
            </h2>
            <p className="mt-4 text-lg text-muted">{t.checkText}</p>
          </div>
          <BeforeAfter />
        </section>

        {/* 3. Scroll story */}
        <section id="how" aria-labelledby="how-h" className="border-y border-line bg-white/50 pt-24">
          <div className="mx-auto max-w-[1180px] px-5">
            <Eyebrow>{t.howEyebrow}</Eyebrow>
            <h2 id="how-h" className="mt-3 max-w-2xl font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
              {t.howTitle}
            </h2>
          </div>
          <ScrollStory />
          <div className="h-16" />
        </section>

        {/* 4. Dashboard reveal */}
        <section className="mx-auto max-w-[1180px] px-5 py-24 sm:py-32">
          <div className="mb-10 grid gap-6 md:grid-cols-2 md:items-end">
            <div>
              <Eyebrow>Ashwas Doctor</Eyebrow>
              <h2 className="mt-3 font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
                {t.doctorTitle}
              </h2>
            </div>
            <p className="text-lg text-muted">
              {t.doctorText}
            </p>
          </div>
          <DashboardReveal />
          <ul className="mt-6 flex flex-wrap gap-2" aria-label={t.verdicts}>
            <li><VerdictBadge verdict="GREEN" label={t.green} /></li>
            <li><VerdictBadge verdict="AMBER" label={t.amber} /></li>
            <li><VerdictBadge verdict="RED" label={t.red} /></li>
          </ul>
        </section>

        {/* 5. Spotlight: what the AI does / doesn't */}
        <section id="ai" aria-labelledby="ai-h" className="border-y border-line bg-white/50 py-24 sm:py-32">
          <div className="mx-auto grid max-w-[1180px] gap-12 px-5">
            <div className="max-w-2xl">
              <Eyebrow>{t.aiEyebrow}</Eyebrow>
              <h2 id="ai-h" className="mt-3 font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
                {t.aiTitle}
              </h2>
              <p className="mt-4 text-lg text-muted">{t.aiText}</p>
            </div>
            <Spotlight />
            <div className="grid gap-8 md:grid-cols-2">
              <div>
                <h3 className="font-display text-2xl font-semibold">{t.aiDoesTitle}</h3>
                <ul className="mt-4 grid gap-3">
                  {t.aiDoes.map((x) => (
                    <li key={x} className="flex gap-3"><Check className="mt-1 size-4 shrink-0 text-primary" aria-hidden />{x}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h3 className="font-display text-2xl font-semibold">{t.aiDoesntTitle}</h3>
                <ul className="mt-4 grid gap-3">
                  {t.aiDoesnt.map((x) => (
                    <li key={x} className="flex gap-3"><X className="mt-1 size-4 shrink-0 text-ink" aria-hidden />{x}</li>
                  ))}
                </ul>
                <p className="mt-6 rounded-[14px] border border-line bg-paper p-4 text-sm">
                  {t.checker}
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* 6. Particle map */}
        <section aria-labelledby="impact-h" className="relative overflow-hidden bg-night text-paper">
          <div className="mx-auto grid max-w-[1180px] items-center gap-8 px-5 py-24 md:grid-cols-[1fr_1.1fr]">
            <div>
              <Eyebrow dark>{t.whyEyebrow}</Eyebrow>
              <h2 id="impact-h" className="mt-3 font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
                {t.whyTitle}
              </h2>
              <dl className="mt-8 grid gap-6">
                <div>
                  <dt className="text-paper/70">{t.stat1}</dt>
                  <dd className="font-display text-5xl font-bold text-accent">495,000</dd>
                </div>
                <div>
                  <dt className="text-paper/70">{t.stat2}</dt>
                  <dd className="font-display text-5xl font-bold">145,000</dd>
                </div>
                <div>
                  <dt className="text-paper/70">{t.stat3}</dt>
                  <dd className="font-display text-5xl font-bold">7</dd>
                </div>
              </dl>
              <p className="mt-6 max-w-md text-sm text-paper/60">
                {t.whyText}
              </p>
            </div>
            <ParticleMap />
          </div>
        </section>

        {/* 7. Who it's for */}
        <section aria-labelledby="who-h" className="mx-auto max-w-[1180px] px-5 py-24 sm:py-32">
          <Eyebrow>{t.whoEyebrow}</Eyebrow>
          <h2 id="who-h" className="mt-3 max-w-2xl font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
            {t.whoTitle}
          </h2>
          <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {t.people.map((p, i) => (
              <li key={p.who} className="flex flex-col rounded-[16px] border border-line bg-white p-5">
                <span className="font-mono text-[13px] text-muted">0{i + 1}</span>
                <h3 className="mt-2 font-display text-xl font-semibold">{p.who}</h3>
                <p className="mt-2 flex-1 text-[15px] leading-relaxed">{p.get}</p>
                <p className="mt-4 border-t border-line pt-3 text-sm text-muted">{p.pays}</p>
              </li>
            ))}
          </ul>
        </section>

        {/* 8. Applink & Banglalink */}
        <section id="applink" aria-labelledby="applink-h" className="border-t border-line bg-primary-soft/60">
          <div className="mx-auto grid max-w-[1180px] items-center gap-10 px-5 py-24 md:grid-cols-[1.2fr_1fr]">
            <div>
              <Eyebrow>{t.applinkEyebrow}</Eyebrow>
              <h2 id="applink-h" className="mt-3 font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
                {t.applinkTitle}
              </h2>
              <p className="mt-4 text-lg text-muted">
                {t.applinkText}
              </p>
              <dl className="mt-8 grid gap-x-8 gap-y-4 sm:grid-cols-2">
                {t.applink.map(([k, v]) => (
                  <div key={k}>
                    <dt className="font-mono text-sm font-semibold text-primary">{k}</dt>
                    <dd className="mt-0.5 text-[15px]">{v}</dd>
                  </div>
                ))}
              </dl>
            </div>
            <TiltPhone />
          </div>
        </section>

        {/* 9. Questions */}
        <section id="faq" aria-labelledby="faq-h" className="mx-auto max-w-[1180px] px-5 py-24 sm:py-32">
          <Eyebrow>{t.faqEyebrow}</Eyebrow>
          <h2 id="faq-h" className="mt-3 max-w-2xl font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
            {t.faqTitle}
          </h2>
          <div className="mt-10 max-w-3xl divide-y divide-line border-y border-line">
            {t.faq.map(([q, a]) => (
              <details key={q} className="faq group">
                <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 py-4 font-display text-xl font-semibold">
                  {q}
                  <Plus className="size-5 shrink-0 text-primary transition-transform duration-[var(--dur-base)] group-open:rotate-45" aria-hidden />
                </summary>
                <p className="pb-5 text-lg leading-relaxed text-muted">{a}</p>
              </details>
            ))}
          </div>
        </section>
      </main>

      {/* 10. Footer */}
      <footer className="bg-night text-paper/70">
        <div className="mx-auto grid max-w-[1180px] gap-8 px-5 py-14 md:grid-cols-[1.4fr_1fr_1fr]">
          <div>
            <p className="font-display text-2xl font-bold text-paper">
              Ashwas<span lang="bn" className="ml-2 font-bangla text-lg font-normal text-paper/60">আশ্বাস</span>
            </p>
            <p className="mt-2"><em className="font-serif text-lg">Doctor er ashwas, poribarer ashwas.</em></p>
            <p className="mt-4 text-sm">{t.footerTag}</p>
          </div>
          <nav aria-label="Product" className="grid content-start gap-2 text-sm">
            <span className="text-[13px] font-semibold uppercase tracking-[0.16em] text-paper/50">{t.product}</span>
            <Link href="/try" className="hover:text-paper">{t.tryCta}</Link>
            <Link href="/vd" className="hover:text-paper">{t.vdApp}</Link>
            <Link href="/doctor" className="hover:text-paper">{dict.header.nav.doctor}</Link>
            <Link href="/family" className="hover:text-paper">{dict.header.nav.family}</Link>
          </nav>
          <nav aria-label="About" className="grid content-start gap-2 text-sm">
            <span className="text-[13px] font-semibold uppercase tracking-[0.16em] text-paper/50">{t.about}</span>
            <Link href="/privacy" className="hover:text-paper">{t.privacy}</Link>
            <Link href="/terms" className="hover:text-paper">{t.terms}</Link>
            <Link href="/contact" className="hover:text-paper">{t.contact}</Link>
          </nav>
        </div>
      </footer>
      <Analytics />
    </PageFade>
  );
}
