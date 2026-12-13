import { AlertTriangle, CheckCircle2, Clock } from "lucide-react";
import type { Verdict } from "@/lib/api";

const STYLE: Record<Verdict, { label: string; color: string; Icon: typeof Clock }> = {
  GREEN: { label: "Plan OK", color: "var(--color-verdict-green)", Icon: CheckCircle2 },
  AMBER: { label: "Doctor reviewing", color: "var(--color-verdict-amber)", Icon: Clock },
  RED: { label: "Refer now", color: "var(--color-verdict-red)", Icon: AlertTriangle },
};

// Verdict colours only ever mean a clinical verdict, and always come with the word and an icon.
export function VerdictBadge({ verdict, label, size = "md" }: { verdict: Verdict; label?: string; size?: "sm" | "md" }) {
  const s = STYLE[verdict];
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full font-semibold uppercase tracking-wide ${size === "sm" ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-[13px]"}`}
      style={{ background: `color-mix(in srgb, ${s.color} 12%, transparent)`, color: `color-mix(in srgb, ${s.color} 50%, var(--color-ink))` }}
    >
      <s.Icon aria-hidden className={size === "sm" ? "size-3" : "size-3.5"} style={{ color: s.color }} />
      {verdict} · {label ?? s.label}
    </span>
  );
}
