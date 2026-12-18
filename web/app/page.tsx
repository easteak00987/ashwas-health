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

// Inter has no taka sign; Hind Siliguri does.
const Tk = () => <span lang="bn" className="font-bangla">৳</span>;

const AI_DOES = [
  "Reads messy Banglish or Bangla SMS into a structured case",
  "Recognises brand names and proposes the generic (the drug list decides)",
  "Asks one short question when weight, age or breathing rate is missing",
  "Writes the reply text from what the rules allowed",
  "Summarises each case for the reviewing doctor",
  "Reads free-text check-ins and writes the weekly family summary",
];
const AI_DOESNT = [
  "Decide GREEN, AMBER or RED: a fixed rule engine does",
  "Choose a drug or a dose: the rules and the doctor do",
  "Approve a case: an MBBS doctor approves every AMBER case",
  "Talk to patients about a diagnosis: patients never ask the AI",
];

const PEOPLE = [
  { who: "Village doctor", get: "A guideline check on their plan within a minute, by SMS on any phone, and a safe answer when a case is beyond them.", pays: "Monthly Applink subscription; pricing announced at launch" },
  { who: "Patient", get: "Daily medicine reminders by Flash SMS and a simple check-in: 1 bhalo, 2 kharap, 3 oshudh kheyechi. Home readings (BP, sugar, oxygen, temperature) by SMS.", pays: "Nothing to install; consent by OTP" },
  { who: "Son or daughter", get: "An SMS when a parent misses medicine or feels unwell, and a short weekly summary, from Dhaka or abroad.", pays: "Kemon Achen subscription for a parent" },
  { who: "MBBS doctor", get: "A review queue sorted by urgency, with the AI's summary, the rule that fired and the guideline. Approve or edit in seconds.", pays: <>Doctor-reviewed cases are charged <Tk />10 through Applink CaaS</> },
];

const APPLINK: [string, React.ReactNode][] = [
  ["SMS", "Cases in, verdicts out, family alerts, weekly summaries"],
  ["Flash SMS", "Medicine reminders that pop up on screen, even on the oldest phones"],
  ["USSD", "A menu for readings, \"my medicines\" and check-in, in plain ASCII. Built and tested; live once Applink assigns our USSD code"],
  ["OTP", "The patient's consent before Kemon Achen starts. Never used as a login"],
  ["Subscription", "Village doctors and families subscribe monthly"],
  ["CaaS", <><Tk />10 for each case a doctor reviews</>],
];

const FAQ: [string, React.ReactNode][] = [
  ["What does it cost?", <>A case a doctor reviews costs the village doctor <Tk />10, charged through Applink and confirmed with a code on their phone. Monthly subscriptions for village doctors and for families: pricing announced at launch. SMS (and USSD, once live) are charged by the mobile operator as usual. Ashwas&apos;s own fees are always shown and confirmed on the phone first.</>],
  ["Who sees my data?", <>The MBBS doctors who review cases, the village doctor who sent the case, and for Kemon Achen only the one family member the patient agreed to. A hospital receiving a referral sees a short summary for 72 hours, without the patient&apos;s or family&apos;s phone numbers. Every look and every action is recorded. Details on the <Link href="/privacy" className="underline underline-offset-2">privacy page</Link>.</>],
  ["How do I stop?", <>Reply <span className="code">STOP</span> to any Kemon Achen SMS. The family can also stop it from the family view. To delete the patient&apos;s records, reply <span className="code">MUCHUN</span> from the patient&apos;s phone.</>],
  ["Does it replace my doctor?", <>No. Ashwas checks a village doctor&apos;s plan against guideline rules and asks a registered MBBS doctor to review the cases that need one. The village doctor stays responsible for the patient, and in an emergency you call 999 or go to the hospital.</>],
  ["Which phones work?", <>Any phone on the Banglalink network that can send an SMS, including button phones. Check-ins, readings and the medicine list all work by SMS; a USSD menu is ready for when Applink assigns our code. No app and no internet are needed. The doctor dashboard and family view need a web browser.</>],
];

function Eyebrow({ children, dark }: { children: React.ReactNode; dark?: boolean }) {
  return <p className={`text-[13px] font-semibold uppercase tracking-[0.16em] ${dark ? "text-accent" : "text-primary"}`}>{children}</p>;
}

export default function Home() {
  return (
    <PageFade>
      <SmoothScroll />
      <a href="#main" className="sr-only z-50 rounded-lg bg-accent px-4 py-2 text-ink focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        Skip to content
      </a>
      <header data-dark className="absolute inset-x-0 top-0 z-30">
        <nav aria-label="Main" className="mx-auto flex max-w-[1180px] items-center gap-6 px-5 py-5 text-sm text-paper/80">
          <Link href="/" className="font-display text-lg font-bold tracking-tight text-paper">
            Ashwas<span lang="bn" className="ml-1.5 font-bangla text-sm font-normal text-paper/60">আশ্বাস</span>
          </Link>
          <a href="#how" className="hover:text-paper max-sm:hidden">How it works</a>
          <a href="#ai" className="hover:text-paper max-sm:hidden">The AI</a>
          <a href="#applink" className="hover:text-paper max-sm:hidden">Applink</a>
          <Link href="/doctor" className="ml-auto hover:text-paper">Ashwas Doctor</Link>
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
              Reassurance, <em className="font-serif font-normal">on any phone.</em>
            </h1>
            <p className="max-w-2xl text-lg leading-relaxed text-paper/75 sm:text-xl">
              A village doctor texts a case and the medicine they plan to give. Within a minute Ashwas checks it against the guideline. Hard cases go to
              an MBBS doctor, danger signs go straight to hospital, and the family hears how their parent is doing.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <Link href="/try" className="inline-flex whitespace-nowrap min-h-12 items-center gap-2 rounded-[10px] bg-accent px-5 font-semibold text-ink hover:brightness-95">
                Try Ashwas <ArrowRight className="size-4" aria-hidden />
              </Link>
              <Link href="/doctor" className="inline-flex whitespace-nowrap min-h-12 items-center rounded-[10px] border border-paper/25 px-5 text-paper hover:border-paper/60">
                Open Ashwas Doctor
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
              Written the way <em className="font-serif font-normal">doctors actually text.</em>
            </h2>
            <p className="mt-4 text-lg text-muted">Drag the divider. On the left, the SMS as it arrives. On the right, the case Ashwas checks.</p>
          </div>
          <BeforeAfter />
        </section>

        {/* 3. Scroll story */}
        <section id="how" aria-labelledby="how-h" className="border-y border-line bg-white/50 pt-24">
          <div className="mx-auto max-w-[1180px] px-5">
            <Eyebrow>How it works</Eyebrow>
            <h2 id="how-h" className="mt-3 max-w-2xl font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
              One SMS, <em className="font-serif font-normal">five steps.</em>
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
                Every hard case <em className="font-serif font-normal">gets a real doctor.</em>
              </h2>
            </div>
            <p className="text-lg text-muted">
              Cases sorted by urgency, the AI&apos;s summary, the rule that fired and the guideline it cites. The doctor approves or edits, and every action
              is logged with their name and BMDC number.
            </p>
          </div>
          <DashboardReveal />
          <ul className="mt-6 flex flex-wrap gap-2" aria-label="The three verdicts">
            <li><VerdictBadge verdict="GREEN" label="Plan matches the guideline: reply goes straight back" /></li>
            <li><VerdictBadge verdict="AMBER" label="A doctor reviews first" /></li>
            <li><VerdictBadge verdict="RED" label="Danger sign: refer now, family alerted" /></li>
          </ul>
        </section>

        {/* 5. Spotlight: what the AI does / doesn't */}
        <section id="ai" aria-labelledby="ai-h" className="border-y border-line bg-white/50 py-24 sm:py-32">
          <div className="mx-auto grid max-w-[1180px] gap-12 px-5">
            <div className="max-w-2xl">
              <Eyebrow>The AI</Eyebrow>
              <h2 id="ai-h" className="mt-3 font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
                The AI reads. <em className="font-serif font-normal">It never decides.</em>
              </h2>
              <p className="mt-4 text-lg text-muted">Move your cursor over the message to see what Ashwas pulls out of it.</p>
            </div>
            <Spotlight />
            <div className="grid gap-8 md:grid-cols-2">
              <div>
                <h3 className="font-display text-2xl font-semibold">What the AI does</h3>
                <ul className="mt-4 grid gap-3">
                  {AI_DOES.map((t) => (
                    <li key={t} className="flex gap-3"><Check className="mt-1 size-4 shrink-0 text-primary" aria-hidden />{t}</li>
                  ))}
                </ul>
              </div>
              <div>
                <h3 className="font-display text-2xl font-semibold">What it never does</h3>
                <ul className="mt-4 grid gap-3">
                  {AI_DOESNT.map((t) => (
                    <li key={t} className="flex gap-3"><X className="mt-1 size-4 shrink-0 text-ink" aria-hidden />{t}</li>
                  ))}
                </ul>
                <p className="mt-6 rounded-[14px] border border-line bg-paper p-4 text-sm">
                  An output checker reads every reply before it is sent. If the text names a drug or a number the rules did not allow, it is thrown
                  away and a fixed template is sent instead.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* 6. Particle map */}
        <section aria-labelledby="impact-h" className="relative overflow-hidden bg-night text-paper">
          <div className="mx-auto grid max-w-[1180px] items-center gap-8 px-5 py-24 md:grid-cols-[1fr_1.1fr]">
            <div>
              <Eyebrow dark>Why it matters</Eyebrow>
              <h2 id="impact-h" className="mt-3 font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
                Most first visits <em className="font-serif font-normal">are to a village doctor.</em>
              </h2>
              <dl className="mt-8 grid gap-6">
                <div>
                  <dt className="text-paper/70">Village doctors in Bangladesh, an estimated</dt>
                  <dd className="font-display text-5xl font-bold text-accent">495,000</dd>
                </div>
                <div>
                  <dt className="text-paper/70">Formal doctors, nurses, paramedics and community health workers combined, about</dt>
                  <dd className="font-display text-5xl font-bold">145,000</dd>
                </div>
                <div>
                  <dt className="text-paper/70">Registered physicians per 10,000 people, about</dt>
                  <dd className="font-display text-5xl font-bold">7</dd>
                </div>
              </dl>
              <p className="mt-6 max-w-md text-sm text-paper/60">
                Many village doctors learn from pharmaceutical sales representatives. Many older patients stop their medicines while their children
                work in Dhaka or abroad.
              </p>
            </div>
            <ParticleMap />
          </div>
        </section>

        {/* 7. Who it's for */}
        <section aria-labelledby="who-h" className="mx-auto max-w-[1180px] px-5 py-24 sm:py-32">
          <Eyebrow>Who it&apos;s for</Eyebrow>
          <h2 id="who-h" className="mt-3 max-w-2xl font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
            Four people, <em className="font-serif font-normal">one case.</em>
          </h2>
          <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {PEOPLE.map((p, i) => (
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
              <Eyebrow>Built on Applink</Eyebrow>
              <h2 id="applink-h" className="mt-3 font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
                No app to install. <em className="font-serif font-normal">The network is the app.</em>
              </h2>
              <p className="mt-4 text-lg text-muted">
                Ashwas runs on Applink by hSenid with Banglalink, so it works on every Banglalink phone, smart or not. Banglalink earns its revenue share
                on every subscription and charge.
              </p>
              <dl className="mt-8 grid gap-x-8 gap-y-4 sm:grid-cols-2">
                {APPLINK.map(([k, v]) => (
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
          <Eyebrow>Questions</Eyebrow>
          <h2 id="faq-h" className="mt-3 max-w-2xl font-display text-[32px] font-semibold leading-tight tracking-[-0.02em] sm:text-[48px]">
            Before you <em className="font-serif font-normal">ask.</em>
          </h2>
          <div className="mt-10 max-w-3xl divide-y divide-line border-y border-line">
            {FAQ.map(([q, a]) => (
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
            <p className="mt-4 text-sm">An AppQuest 2.0 entry. Theme 2: Human Potential, Health &amp; Society.</p>
          </div>
          <nav aria-label="Product" className="grid content-start gap-2 text-sm">
            <span className="text-[13px] font-semibold uppercase tracking-[0.16em] text-paper/50">Product</span>
            <Link href="/try" className="hover:text-paper">Try Ashwas</Link>
            <Link href="/vd" className="hover:text-paper">Village doctor app</Link>
            <Link href="/doctor" className="hover:text-paper">Ashwas Doctor</Link>
            <Link href="/family" className="hover:text-paper">Family view</Link>
          </nav>
          <nav aria-label="About" className="grid content-start gap-2 text-sm">
            <span className="text-[13px] font-semibold uppercase tracking-[0.16em] text-paper/50">About</span>
            <Link href="/privacy" className="hover:text-paper">Privacy</Link>
            <Link href="/terms" className="hover:text-paper">Terms</Link>
            <Link href="/contact" className="hover:text-paper">Contact</Link>
          </nav>
        </div>
      </footer>
      <Analytics />
    </PageFade>
  );
}
