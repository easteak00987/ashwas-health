"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { pretty } from "@/lib/format";

type SignalData = { weeks: string[]; symptoms: { name: string; counts: number[]; unusual?: string[]; unions: Record<string, number> }[] };

const weekLabel = (iso: string, i: number) =>
  i === 4 ? "This week" : new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short" });

// Anonymised case counts by symptom: this week against the 4 weeks before, and by union.
export function Signals() {
  const [data, setData] = useState<SignalData | null>(null);
  const [pick, setPick] = useState("");
  useEffect(() => {
    api<SignalData>("/signals").then(setData, () => setData({ weeks: [], symptoms: [] }));
  }, []);

  if (!data) return <div className="mt-5 h-64 animate-pulse rounded-[16px] bg-white/60" aria-label="Loading" />;
  if (!data.symptoms.length) return <p className="mt-8 text-muted">No cases in the last 5 weeks yet.</p>;

  const s = data.symptoms.find((x) => x.name === pick) ?? data.symptoms[0];
  const max = Math.max(1, ...s.counts);
  const before = s.counts.slice(0, 4).reduce((a, b) => a + b, 0) / 4;

  return (
    <section className="mt-5 grid gap-6 rounded-[16px] border border-line bg-white p-5 lg:grid-cols-[1fr_16rem]" aria-label="Signals">
      <div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <label htmlFor="sym">Symptom</label>
          <select id="sym" value={s.name} onChange={(e) => setPick(e.target.value)} className="min-h-11 rounded-[10px] border border-line bg-white px-3">
            {data.symptoms.map((x) => <option key={x.name} value={x.name}>{pretty(x.name)}</option>)}
          </select>
        </div>
        <h2 className="mt-4 font-display text-xl font-semibold">
          {pretty(s.name)}: {s.counts[4]} case{s.counts[4] === 1 ? "" : "s"} this week
          <span className="font-normal text-muted"> · average {before.toFixed(1)} a week before</span>
        </h2>
        <ol className="mt-5 flex h-48 items-end gap-3" aria-label={`${pretty(s.name)} cases per week`}>
          {s.counts.map((n, i) => (
            <li key={data.weeks[i]} className="flex h-full flex-1 flex-col items-center justify-end gap-1.5">
              <span className="font-mono text-sm tabular-nums">{n}</span>
              <span className={`w-full max-w-16 rounded-t-[6px] ${i === 4 ? "bg-primary" : "bg-primary-soft"}`} style={{ height: `${(n / max) * 100}%`, minHeight: 2 }} />
              <span className="text-[13px] text-muted">{weekLabel(data.weeks[i], i)}</span>
            </li>
          ))}
        </ol>
      </div>
      <div>
        <h3 className="text-sm font-semibold">By union, this week</h3>
        <ul className="mt-2 grid gap-1 text-sm">
          {Object.entries(s.unions).sort((a, b) => b[1] - a[1]).map(([u, n]) => (
            <li key={u} className="flex justify-between border-b border-line py-1.5"><span>{u}{s.unusual?.includes(u) && " · Unusual rise"}</span><span className="font-mono tabular-nums">{n}</span></li>
          ))}
          {!Object.keys(s.unions).length && <li className="text-muted">None this week.</li>}
        </ul>
        <p className="mt-4 text-[13px] text-muted">Anonymous counts by union. No patient details.</p>
      </div>
    </section>
  );
}
