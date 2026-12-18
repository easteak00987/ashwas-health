import Script from "next/script";

const DOMAIN = process.env.NEXT_PUBLIC_PLAUSIBLE_DOMAIN ?? "";

/** Cookieless visitor counts (Plausible), only on public pages and only when NEXT_PUBLIC_PLAUSIBLE_DOMAIN is set.
 *  Plausible reads utm_* parameters itself, so campaign tags are kept. Never add this to /doctor, /family, /patient, /admin or /r. */
export function Analytics() {
  if (!DOMAIN) return null;
  return <Script defer data-domain={DOMAIN} src="https://plausible.io/js/script.js" strategy="afterInteractive" />;
}
