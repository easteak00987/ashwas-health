"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { pretty } from "@/lib/format";

type Check = { count: number; baseline: number; threshold: number };
type Flag = { union: string; recent: Check; seasonal: Check | null; share: { now: number; before: number | null } };
export type SignalData = { windows: string[]; symptoms: { name: string; counts: number[]; unusual?: string[]; signals?: Flag[]; unions: Record<string, number> }[] };

export const signalCount = (d: SignalData) => d.symptoms.reduce((n, s) => n + (s.signals?.length ?? 0), 0);

// Each bar is 7 days; the last is the 7 days ending today.
const weekLabel = (iso: string, i: number) =>
  i === 4 ? "Last 7 days" : `From ${new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}`;

// Anonymised case counts by symptom: the last 7 days against the 4 windows of 7 days before, and by union.
export function Signals() {
  const [data, setData] = useState<SignalData | null>(null);
  const [pick, setPick] = useState("");
  useEffect(() => {
    api<SignalData>("/signals").then(setData, () => setData({ windows: [], symptoms: [] }));
  }, []);

  if (!data) return <div className="mt-5 h-64 animate-pulse rounded-[16px] bg-white/60" aria-label="Loading" />;
  if (!data.symptoms.length) return <p className="mt-8 text-muted">No cases in the last 5 weeks yet.</p>;

  const s = data.symptoms.find((x) => x.name === pick) ?? data.symptoms[0];
  const max = Math.max(1, ...s.counts);
  const before = s.counts.slice(0, 4).reduce((a, b) => a + b, 0) / 4;

  const flags = data.symptoms.flatMap((x) => (x.signals ?? []).map((f) => ({ ...f, name: x.name })));

  return (
    <>
    <section className="mt-5 rounded-[16px] border border-line bg-white p-5" aria-label="Outbreak signals">
      <h2 className="font-display text-lg font-semibold">Outbreak signals, last 7 days</h2>
      {flags.length ? (
        <ul className="mt-3 grid gap-3">
          {flags.map((f) => (
            <li key={f.name + f.union} className="rounded-[12px] border border-verdict-amber/40 bg-verdict-amber/10 p-3 text-sm">
              <p className="font-semibold">{pretty(f.name)} in {f.union}: {f.recent.count} cases in the last 7 days</p>
              <p className="mt-1 text-muted">
                Rising: the recent level was {f.recent.baseline} a week, and the alarm starts at {f.recent.threshold}.{" "}
                {f.seasonal
                  ? `Above normal for this time of year: usually ${f.seasonal.baseline}, alarm above ${f.seasonal.threshold}.`
                  : "No seasonal check yet: it needs 3 years of data from this union."}{" "}
                {f.share.before === null
                  ? ""
                  : `${pretty(f.name)} is ${Math.round(f.share.now * 100)}% of all cases now, against ${Math.round(f.share.before * 100)}% before.`}
              </p>
              <p className="mt-1">Village doctors in {f.union} were sent an SMS to watch for danger signs. Tell the upazila health officer.</p>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-muted">No union is above its usual level in the last 7 days.</p>
      )}
      <p className="mt-3 text-[13px] text-muted">
        A union is flagged when cases rise well above recent weeks, the symptom is a bigger share of all cases than before, and, once 3 years of data exist, cases are above the same weeks in
        earlier years. Tested on Bangladesh&apos;s national monthly dengue counts 2013–2026 (OpenDengue): it flagged 6 of 7
        epidemic years, 1.7 months before the peak on average, with no alarms in the 7 other years.
      </p>
    </section>
    <section className="mt-5 grid gap-6 rounded-[16px] border border-line bg-white p-5 lg:grid-cols-[1fr_16rem]" aria-label="Signals">
      <div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <label htmlFor="sym">Symptom</label>
          <select id="sym" value={s.name} onChange={(e) => setPick(e.target.value)} className="min-h-11 rounded-[10px] border border-line bg-white px-3">
            {data.symptoms.map((x) => <option key={x.name} value={x.name}>{pretty(x.name)}</option>)}
          </select>
        </div>
        <h2 className="mt-4 font-display text-xl font-semibold">
          {pretty(s.name)}: {s.counts[4]} case{s.counts[4] === 1 ? "" : "s"} in the last 7 days
          <span className="font-normal text-muted"> · average {before.toFixed(1)} per 7 days before</span>
        </h2>
        <ol className="mt-5 flex h-48 items-end gap-3" aria-label={`${pretty(s.name)} cases per week`}>
          {s.counts.map((n, i) => (
            <li key={data.windows[i]} className="flex h-full flex-1 flex-col items-center justify-end gap-1.5">
              <span className="font-mono text-sm tabular-nums">{n}</span>
              <span className={`w-full max-w-16 rounded-t-[6px] ${i === 4 ? "bg-primary" : "bg-primary-soft"}`} style={{ height: `${(n / max) * 100}%`, minHeight: 2 }} />
              <span className="text-[13px] text-muted">{weekLabel(data.windows[i], i)}</span>
            </li>
          ))}
        </ol>
      </div>
      <div>
        <h3 className="text-sm font-semibold">By union, last 7 days</h3>
        <ul className="mt-2 grid gap-1 text-sm">
          {Object.entries(s.unions).sort((a, b) => b[1] - a[1]).map(([u, n]) => (
            <li key={u} className="flex justify-between border-b border-line py-1.5"><span>{u}{s.unusual?.includes(u) && " · Unusual rise"}</span><span className="font-mono tabular-nums">{n}</span></li>
          ))}
          {!Object.keys(s.unions).length && <li className="text-muted">None in the last 7 days.</li>}
        </ul>
        <p className="mt-4 text-[13px] text-muted">Anonymous counts by union. No patient details.</p>
      </div>
    </section>
    </>
  );
}
