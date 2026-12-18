"use client";

import { useLang } from "@/lib/i18n";
import { useState } from "react";
import { useStatus } from "@/lib/status";

export function ModeBar({ live, enabled }: { live: boolean; enabled: boolean }) {
  const bn = useLang() === "bn";
  const { status, down } = useStatus();
  const [unavailable, setUnavailable] = useState(false);
  if (!enabled && !live) return null;
  async function change() {
    if (!live) {
      const ready = await fetch("/carrier-ready", { cache: "no-store" }).then(r => r.status === 204).catch(() => false);
      setUnavailable(!ready);
      if (!ready) return;
    }
    if (!live && !window.confirm(bn ? "শুধু অনুমোদিত নম্বর। আসল SMS যাবে। চালিয়ে যাবেন?" : "Approved numbers only. Real SMS may be sent. Continue?")) return;
    document.cookie = "ashwas_mode=" + (live ? "demo" : "carrier") + "; Path=/; SameSite=Lax" + (location.protocol === "https:" ? "; Secure" : "");
    window.location.replace(live ? "/try" : "/vd");
  }
  return <aside className="flex flex-wrap items-center justify-center gap-3 border-b border-line bg-paper px-4 py-2 text-sm text-ink">
    <strong>{live ? (bn ? "লাইভ পরীক্ষা" : "Live testing") : (bn ? "ডেমো" : "Demo")}</strong>
    <span>{live ? (bn ? "অনুমোদিত সিমে আসল SMS" : "Real SMS · approved SIMs only") :
      (bn ? "আসল SMS বা চার্জ নেই" : "Simulated SMS · no charges")}</span>
    {live && status?.registration_paused && <span>{bn ? "চার্জ নিশ্চিত না হওয়া পর্যন্ত নতুন নিবন্ধন বন্ধ" : "New registrations paused pending fee confirmation"}</span>}
    {live && status?.callbacks_paused && <span>{bn ? "ফোন থেকে SMS উত্তর গ্রহণ বন্ধ" : "Incoming SMS replies paused"}</span>}
    {down && <span role="alert">{bn ? "সংযোগ নেই" : "Service unavailable"}</span>}
    {unavailable && <span role="alert">{bn ? "লাইভ সেবা এখন প্রস্তুত নয়। ডেমো চালু আছে।" : "Live service unavailable. You are still in demo."}</span>}
    <button className="rounded-lg border border-line px-3 py-2 font-medium text-primary" onClick={change}>
      {live ? (bn ? "ডেমোতে ফিরুন" : "Back to demo") : (bn ? "লাইভ পরীক্ষা" : "Try live SMS")}
    </button>
  </aside>;
}
