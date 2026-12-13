"use client";

import { useCallback, useEffect, useState } from "react";
import { api, post, type Me } from "@/lib/api";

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

/** Phone number, then the 6-digit code sent by SMS. Doctors can also ask for an account here. */
export function SignIn({ title, intro, allowSignup = false, onDone }: { title: string; intro: string; allowSignup?: boolean; onDone: () => void }) {
  const [mode, setMode] = useState<Mode>("signin");
  const [phone, setPhone] = useState("");
  const [name, setName] = useState("");
  const [bmdc, setBmdc] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [sandboxCode, setSandboxCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const message = (e: unknown) => String(e).replace(/^Error: \d+: /, "");

  async function requestCode(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await post<{ sent: boolean; sandbox_code?: string }>(mode === "signup" ? "/auth/signup" : "/auth/code", mode === "signup" ? { phone, name, bmdc } : { phone });
      setSent(true);
      setSandboxCode(r.sandbox_code ?? "");
      if (r.sandbox_code) setCode(r.sandbox_code);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  async function verify(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await post("/auth/verify", { phone, code });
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
    <main className="mx-auto w-full max-w-md flex-1 px-5 py-16">
      <h1 className="font-display text-3xl font-bold tracking-tight">{mode === "signup" ? "Ask for a doctor account" : title}</h1>
      <p className="mt-2 text-muted">{mode === "signup" ? "An admin checks your BMDC registration before you can review cases." : intro}</p>
      {!sent ? (
        <form onSubmit={requestCode} className="mt-6 grid gap-4">
          {mode === "signup" && (
            <>
              <label className="text-sm font-medium">Full name<input required minLength={3} maxLength={80} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} className={field} /></label>
              <label className="text-sm font-medium">BMDC registration number<input required minLength={3} maxLength={20} value={bmdc} onChange={(e) => setBmdc(e.target.value)} className={`${field} code`} /></label>
            </>
          )}
          <label className="text-sm font-medium">
            Mobile number
            <input required type="tel" inputMode="tel" autoComplete="tel" maxLength={20} value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="01XXXXXXXXX" className={`${field} code`} />
          </label>
          <button disabled={busy} className={button}>{busy ? "Sending…" : "Send me a code"}</button>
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
      {error && <p role="alert" className="mt-4 text-sm text-verdict-red">{error}</p>}
      {allowSignup && !sent && (
        <p className="mt-8 text-sm text-muted">
          {mode === "signin" ? "New MBBS doctor? " : "Already have an account? "}
          <button type="button" onClick={() => setMode(mode === "signin" ? "signup" : "signin")} className="text-primary underline underline-offset-2">
            {mode === "signin" ? "Ask for an account" : "Sign in"}
          </button>
        </p>
      )}
    </main>
  );
}
