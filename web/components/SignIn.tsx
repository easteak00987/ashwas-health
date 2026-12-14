"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, post, type Me } from "@/lib/api";
import { useStatus } from "@/lib/status";

/** The signed-in account: undefined while loading, null when signed out. */
export function useMe() {
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  const refresh = useCallback(() => api<Me>("/auth/me").then(setMe, () => setMe(null)), []);
  useEffect(() => {
    refresh();
  }, [refresh]);
  const signOut = async () => {
    await post("/auth/logout");
    setMe(null);
  };
  return { me, refresh, signOut };
}

type Mode = "signin" | "signup";

// Cloudflare Turnstile (invisible) on the code request, only when a site key is configured.
const TURNSTILE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY ?? "";
type Turnstile = { render: (el: HTMLElement, o: { sitekey: string; callback: (t: string) => void; "expired-callback": () => void }) => string; reset: (id: string) => void };

function useTurnstile() {
  const [el, box] = useState<HTMLDivElement | null>(null); // callback ref: the widget renders once the box exists
  const [token, setToken] = useState("");
  const widget = useRef("");
  useEffect(() => {
    if (!TURNSTILE_KEY || !el) return;
    const render = () => {
      const ts = (window as unknown as { turnstile?: Turnstile }).turnstile;
      if (ts && !widget.current) widget.current = ts.render(el, { sitekey: TURNSTILE_KEY, callback: setToken, "expired-callback": () => setToken("") });
    };
    if (!document.getElementById("cf-turnstile")) {
      const s = Object.assign(document.createElement("script"), { id: "cf-turnstile", src: "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit", async: true });
      s.onload = render;
      document.head.append(s);
    } else render();
  }, [el]);
  const reset = () => {
    const ts = (window as unknown as { turnstile?: Turnstile }).turnstile;
    if (ts && widget.current) ts.reset(widget.current);
    setToken("");
  };
  return { box, token, reset };
}

/** Phone number, then the 6-digit code sent by SMS. Doctors can also ask for an account here. */
export function SignIn({ title, intro, allowSignup = false, village = false, demo, onDone }: {
  title: string; intro: string; allowSignup?: boolean; village?: boolean; demo?: string; onDone: () => void;
}) {
  const [mode, setMode] = useState<Mode>("signin");
  const [phone, setPhone] = useState("");
  const [name, setName] = useState("");
  const [bmdc, setBmdc] = useState("");
  const [union, setUnion] = useState("");
  const [upazila, setUpazila] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const { status } = useStatus();
  const [sandboxCode, setSandboxCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { box: turnstileBox, token: turnstileToken, reset: resetTurnstile } = useTurnstile();

  const message = (e: unknown) => String(e).replace(/^Error: \d+: /, "");

  async function requestCode(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const extra = TURNSTILE_KEY ? { turnstile: turnstileToken } : {};
      const [path, body] = mode === "signin" ? ["/auth/code", { phone }] : village ? ["/auth/village-signup", { phone, name, union, upazila }] : ["/auth/signup", { phone, name, bmdc }];
      const r = await post<{ sent: boolean; sandbox_code?: string }>(path, { ...body, ...extra });
      setSent(true);
      setSandboxCode(r.sandbox_code ?? "");
      if (r.sandbox_code) setCode(r.sandbox_code);
    } catch (err) {
      setError(message(err));
      if (TURNSTILE_KEY) resetTurnstile();
    } finally {
      setBusy(false);
    }
  }

  async function verify(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await post("/auth/verify", { phone, code, ...(village && mode === "signup" ? { village: { name, union, upazila } } : {}) });
      onDone();
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  const field = "mt-1 block min-h-11 w-full rounded-[10px] border border-line bg-white px-3";
  const button = "inline-flex min-h-11 items-center justify-center whitespace-nowrap rounded-[10px] bg-primary px-5 font-medium text-paper disabled:opacity-50";

  return (
    <main id="main" className="mx-auto w-full max-w-md flex-1 px-5 py-16">
      <h1 className="font-display text-[32px] font-bold tracking-tight">{mode === "signup" ? (village ? "Join Ashwas Check" : "Ask for a doctor account") : title}</h1>
      <p className="mt-2 text-muted">{mode === "signup" ? (village ? "The same as texting REG by SMS. Your account is made once the code proves this is your phone." : "An admin checks your BMDC registration before you can review cases.") : intro}</p>
      {demo && mode === "signin" && status?.env === "sandbox" && status.applink === "mock" && (
        <p className="mt-4 rounded-[10px] bg-primary-soft px-3 py-2 text-sm">Demo: {demo}</p>
      )}
      {!sent ? (
        <form onSubmit={requestCode} className="mt-6 grid gap-4">
          {mode === "signup" && village && (
            <>
              <label className="text-sm font-medium">Full name<input required minLength={3} maxLength={80} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} className={field} /></label>
              <div className="grid grid-cols-2 gap-3">
                <label className="text-sm font-medium">Union<input required minLength={2} maxLength={60} value={union} onChange={(e) => setUnion(e.target.value)} className={field} /></label>
                <label className="text-sm font-medium">Upazila<input required minLength={2} maxLength={60} value={upazila} onChange={(e) => setUpazila(e.target.value)} className={field} /></label>
              </div>
              <p className="text-sm text-muted">Ashwas Check is a Banglalink subscription of Tk 50 a month plus VAT on this number, billed through Applink. A case an MBBS doctor reviews costs Tk 10. Banglalink texts you first, and nothing is charged until you reply A to 21213. Text STOP to end it.</p>
            </>
          )}
          {mode === "signup" && !village && (
            <>
              <label className="text-sm font-medium">Full name<input required minLength={3} maxLength={80} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} className={field} /></label>
              <label className="text-sm font-medium">BMDC registration number<input required minLength={3} maxLength={20} value={bmdc} onChange={(e) => setBmdc(e.target.value)} className={`${field} code`} /></label>
            </>
          )}
          <label className="text-sm font-medium">
            Mobile number
            <input required type="tel" inputMode="tel" autoComplete="tel" maxLength={20} value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="01XXXXXXXXX" className={`${field} code`} />
          </label>
          {TURNSTILE_KEY && <div ref={turnstileBox} />}
          <button disabled={busy || (!!TURNSTILE_KEY && !turnstileToken)} className={button}>{busy ? "Sending…" : "Send me a code"}</button>
        </form>
      ) : (
        <form onSubmit={verify} className="mt-6 grid gap-4">
          <p className="text-sm">If <span className="code">{phone}</span> {mode === "signup" ? "can sign up" : "has access"}, a 6-digit code is on its way by SMS.</p>
          {sandboxCode && <p className="rounded-[10px] bg-primary-soft px-3 py-2 text-sm">Sandbox: no SMS is sent, so the code is filled in for you.</p>}
          <label className="text-sm font-medium">
            Code
            <input required inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} className={`${field} code tracking-[0.3em]`} />
          </label>
          <div className="flex flex-wrap gap-3">
            <button disabled={busy} className={button}>{busy ? "Checking…" : "Sign in"}</button>
            <button type="button" onClick={() => setSent(false)} className="min-h-11 whitespace-nowrap rounded-[10px] px-3 text-sm text-muted hover:text-ink">Use another number</button>
          </div>
        </form>
      )}
      {error && <p role="alert" className="mt-4 text-sm text-verdict-red-strong">{error}</p>}
      {allowSignup && !sent && (
        <p className="mt-8 text-sm text-muted">
          {mode === "signin" ? (village ? "New village doctor? " : "New MBBS doctor? ") : "Already have an account? "}
          <button type="button" onClick={() => setMode(mode === "signin" ? "signup" : "signin")} className="text-primary underline underline-offset-2">
            {mode === "signin" ? (village ? "Join Ashwas" : "Ask for an account") : "Sign in"}
          </button>
        </p>
      )}
    </main>
  );
}
