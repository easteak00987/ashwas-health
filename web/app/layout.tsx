import type { Metadata, Viewport } from "next";
import { Hind_Siliguri, Instrument_Serif, Inter, Inter_Tight, JetBrains_Mono } from "next/font/google";
import Script from "next/script";
import "./globals.css";
import { ErrorMonitor } from "@/components/ErrorMonitor";
import { ModeBar } from "@/components/ModeBar";
import { cookies } from "next/headers";

// Only the two faces the hero paints first are preloaded; the rest load on use, so they do not hold back the first paint on slow networks.
const interTight = Inter_Tight({ variable: "--font-inter-tight", subsets: ["latin"], weight: ["600", "700"] });
const instrumentSerif = Instrument_Serif({ variable: "--font-instrument-serif", subsets: ["latin"], weight: "400", style: "italic", preload: false });
const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });
const hind = Hind_Siliguri({ variable: "--font-hind-siliguri", subsets: ["bengali"], weight: ["400", "600"], preload: false });
const mono = JetBrains_Mono({ variable: "--font-jetbrains-mono", subsets: ["latin"], preload: false });

const SITE = process.env.SITE_URL || "http://localhost:3000";
const DESCRIPTION =
  "Doctor er ashwas, poribarer ashwas. Guideline checks for village doctors and daily check-ins for families, by SMS and USSD on any phone.";

export const metadata: Metadata = {
  metadataBase: new URL(SITE),
  title: { default: "Ashwas: reassurance on any phone", template: "%s · Ashwas" },
  description: DESCRIPTION,
  applicationName: "Ashwas",
  openGraph: { type: "website", siteName: "Ashwas", title: "Ashwas: reassurance on any phone", description: DESCRIPTION, locale: "en_BD" },
  twitter: { card: "summary_large_image", title: "Ashwas: reassurance on any phone", description: DESCRIPTION },
};

export const viewport: Viewport = { themeColor: "#0c1210" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const live = (await cookies()).get("ashwas_mode")?.value === "carrier";
  return (
    <html
      data-mode={live ? "carrier" : "demo"}
      lang="en"
      suppressHydrationWarning
      className={`${interTight.variable} ${instrumentSerif.variable} ${inter.variable} ${hind.variable} ${mono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        {/* Set the saved theme and language before first paint, so dark mode never flashes light. */}
        <Script id="theme" strategy="beforeInteractive">{`try{var d=document.documentElement,l=localStorage.getItem("lang");localStorage.getItem("theme")==="dark"&&d.classList.add("dark");if(l==="bn"||(!l&&/^bn/i.test(navigator.language)))d.lang="bn"}catch(e){}`}</Script>
        <a href="#main" className="skip-link">Skip to content</a>
        <ModeBar live={live} enabled={!!process.env.CARRIER_WEB_URL} />
        {children}
        <ErrorMonitor />
      </body>
    </html>
  );
}
