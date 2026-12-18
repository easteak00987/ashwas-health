"use client";

import { useEffect } from "react";

const DSN = process.env.NEXT_PUBLIC_SENTRY_DSN ?? "";
const PHONE = /(?:\+?880|0)1[3-9]\d{8}/g;
const CODE = /\b\d{4,8}\b/g;
const scrub = (s?: string) => s?.replace(PHONE, "01*****").replace(CODE, "******");

/** Sentry in the browser, only when NEXT_PUBLIC_SENTRY_DSN is set; loaded after the page, so it costs nothing otherwise.
 *  No personal data: no IPs or cookies, no request bodies or URLs with codes, phones and 6-digit codes masked. */
export function ErrorMonitor() {
  useEffect(() => {
    if (!DSN) return;
    import("@sentry/browser").then((Sentry) =>
      Sentry.init({
        dsn: DSN,
        tracesSampleRate: 0,
        beforeBreadcrumb: (b) => (b.category === "fetch" || b.category === "xhr" || b.category === "ui.input" ? null : { ...b, message: scrub(b.message) }),
        beforeSend(event) {
          delete event.user;
          if (event.request) event.request = { url: event.request.url?.replace(/\/r\/[^/?#]+/, "/r/[token]") };
          event.message = scrub(event.message);
          event.exception?.values?.forEach((v) => (v.value = scrub(v.value)));
          return event;
        },
      }),
    );
  }, []);
  return null;
}
