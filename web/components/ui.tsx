"use client";

import { Check, Copy } from "lucide-react";
import { useRef, useState } from "react";
import { post, type Me } from "@/lib/api";
import { asciiDigits, LangToggle, useT } from "@/lib/i18n";

const btn = "inline-flex min-h-11 items-center justify-center gap-1.5 whitespace-nowrap rounded-[10px] px-4 text-sm";
export const BUTTON = { primary: `${btn} bg-primary font-medium text-paper disabled:opacity-50`, quiet: `${btn} border border-line hover:border-primary disabled:opacity-50`, danger: `${btn} bg-verdict-red-strong font-medium text-paper disabled:opacity-50` };

/** Copies a code or link and shows a "Copied" tick for two seconds. */
export function CopyButton({ value, label }: { value: string; label: string }) {
  const [done, setDone] = useState(false);
  const t = useT().common;
  return (
    <button
      type="button"
      onClick={() => navigator.clipboard.writeText(value).then(() => { setDone(true); setTimeout(() => setDone(false), 2000); })}
      className="no-print inline-flex min-h-8 items-center gap-1 whitespace-nowrap rounded-[8px] px-2 text-[13px] text-muted hover:bg-primary-soft hover:text-ink"
      aria-label={done ? t.copied : label}
    >
      {done ? <Check className="size-3.5 text-primary" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
      <span aria-live="polite">{done ? t.copied : t.copy}</span>
    </button>
  );
}

/** A phone number you can tap to call. */
export function Tel({ phone, className = "" }: { phone: string; className?: string }) {
  return <a href={`tel:${phone.replace(/[^\d+]/g, "")}`} className={`code underline decoration-line underline-offset-2 hover:decoration-primary ${className}`}>{phone}</a>;
}

/** Only for actions that cannot be undone: the first click asks, then the confirm button is pressed and held. */
export function ConfirmButton({ label, question, confirmLabel, onConfirm, busy, className = BUTTON.quiet }: {
  label: React.ReactNode; question: string; confirmLabel: string; onConfirm: () => void; busy?: boolean; className?: string;
}) {
  const [asking, setAsking] = useState(false);
  const t = useT().common;
  if (!asking) return <button type="button" onClick={() => setAsking(true)} disabled={busy} className={className}>{label}</button>;
  return (
    <span role="group" aria-label={question} className="inline-flex flex-wrap items-center gap-2 text-sm">
      <span>{question} <span className="text-muted">{t.holdToConfirm}</span></span>
      <HoldButton onDone={() => { setAsking(false); onConfirm(); }} disabled={busy} className={BUTTON.danger}>{confirmLabel}</HoldButton>
      <button type="button" onClick={() => setAsking(false)} className={`${btn} text-muted hover:text-ink`}>{t.cancel}</button>
    </span>
  );
}

const HOLD_MS = 600;

/** Pointer: hold for 600 ms while the button fills; let go early to cancel. Keyboard and screen readers confirm with one press. */
function HoldButton({ children, onDone, disabled, className }: { children: React.ReactNode; onDone: () => void; disabled?: boolean; className: string }) {
  const [holding, setHolding] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  const cancel = () => { window.clearTimeout(timer.current); setHolding(false); };
  return (
    <button
      type="button"
      autoFocus
      disabled={disabled}
      onPointerDown={(e) => {
        if (e.button !== 0) return;
        setHolding(true);
        timer.current = window.setTimeout(() => { setHolding(false); onDone(); }, HOLD_MS);
      }}
      onPointerUp={cancel}
      onPointerLeave={cancel}
      onPointerCancel={cancel}
      onContextMenu={(e) => e.preventDefault()}
      onClick={(e) => { if (e.detail === 0) onDone(); }}
      className={`relative overflow-hidden select-none touch-none ${className}`}
    >
      <span
        aria-hidden
        className="absolute inset-0 origin-left bg-black/30"
        style={{ scale: holding ? "1 1" : "0 1", transition: `scale ${holding ? `${HOLD_MS}ms linear` : "200ms var(--ease-out-soft)"}` }}
      />
      <span className="relative">{children}</span>
    </button>
  );
}

/** Grey bars in the shape of the card that is loading, so nothing jumps when data arrives. */
export function CardSkeleton({ lines = 3, className = "" }: { lines?: number; className?: string }) {
  return (
    <div className={`rounded-[14px] border border-line bg-white p-3 ${className}`} aria-hidden>
      <div className="flex items-center gap-2">
        <span className="h-5 w-28 animate-pulse rounded-full bg-line/70" />
        <span className="ml-auto h-3 w-16 animate-pulse rounded bg-line/70" />
      </div>
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="mt-2.5 block h-3.5 animate-pulse rounded bg-line/70" style={{ width: `${90 - i * 18}%` }} />
      ))}
    </div>
  );
}

export function Loading({ children, label }: { children: React.ReactNode; label?: string }) {
  const t = useT().common;
  return <div role="status" aria-label={label ?? t.loading} className="grid gap-2">{children}</div>;
}

const message = (e: unknown) => String(e).replace(/^Error: \d+: /, "");

/** Change mobile number (confirmed by a code to the new number) and delete or close the account. */
export function AccountPanel({ me, onChanged, onGone }: { me: Me; onChanged: () => void; onGone: () => void }) {
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  async function run(f: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await f();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  const field = "mt-1 block min-h-11 w-full rounded-[10px] border border-line bg-white px-3 code";
  const family = me.role === "family";
  const dict = useT();
  const t = dict.account;

  return (
    <section aria-labelledby="acct-h" className="rounded-[16px] border border-line bg-white p-5">
      <h2 id="acct-h" className="font-display text-lg font-semibold">{t.title}</h2>
      <p className="mt-1 text-sm text-muted">{t.signedInAs(me.name || t.familyContact)} · <span className="code">{me.phone}</span></p>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <span className="text-sm font-medium">{dict.common.language}</span>
        <LangToggle />
      </div>
      <p className="mt-1 max-w-sm text-[13px] text-muted">{t.languageHint}</p>

      <form
        className="mt-4 grid max-w-sm gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          run(async () => {
            if (!sent) {
              const r = await post<{ sandbox_code?: string }>("/account/phone/code", { phone });
              setSent(true);
              if (r.sandbox_code) setCode(r.sandbox_code);
            } else {
              await post("/account/phone/verify", { phone, code });
              setSent(false);
              setCode("");
              setPhone("");
              setDone(family ? t.changedFamily : t.changedOther);
              onChanged();
            }
          });
        }}
      >
        <label className="text-sm font-medium">
          {t.newNumber}
          <input required type="tel" inputMode="tel" autoComplete="tel" maxLength={20} value={phone} disabled={sent} onChange={(e) => setPhone(asciiDigits(e.target.value))} placeholder="01XXXXXXXXX" className={field} aria-describedby={error ? "acct-err" : undefined} />
        </label>
        {sent && (
          <label className="text-sm font-medium">
            {t.codeToNew}
            <input required inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" maxLength={6} value={code} onChange={(e) => setCode(asciiDigits(e.target.value))} className={`${field} tracking-[0.3em]`} />
          </label>
        )}
        {error && <p id="acct-err" role="alert" className="text-sm text-verdict-red-strong">{error}</p>}
        {done && <p role="status" className="text-sm text-primary">{done}</p>}
        <div className="flex flex-wrap gap-2">
          <button disabled={busy} className={BUTTON.quiet}>{sent ? t.confirmNew : t.sendToNew}</button>
          {sent && <button type="button" onClick={() => setSent(false)} className="min-h-11 whitespace-nowrap px-3 text-sm text-muted hover:text-ink">{dict.common.cancel}</button>}
        </div>
      </form>

      <div className="mt-6 border-t border-line pt-4">
        <h3 className="text-sm font-semibold">{family ? t.deleteMine : t.closeMine}</h3>
        <p className="mt-1 text-sm text-muted">
          {family ? t.deleteText : t.closeText}
        </p>
        <div className="mt-3">
          <ConfirmButton
            label={family ? t.deleteMine : t.closeMine}
            question={family ? t.deleteQ : t.closeQ}
            confirmLabel={family ? t.deleteYes : t.closeYes}
            busy={busy}
            onConfirm={() => run(async () => { await post("/account/delete"); onGone(); })}
          />
        </div>
      </div>
    </section>
  );
}
