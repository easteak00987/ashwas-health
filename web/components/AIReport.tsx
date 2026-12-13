"use client";

import { useState,useEffect } from "react";
import { api } from "@/lib/api";
import { AIStatus, Decision, type Trace } from "./Decision";

type Run = {total:number; families:number; fields:Record<string,number>; agreement:number; red:number; red_misses:string[];
  green:number; over:number; blocked:number; fallback:number; median_ms:number; misses:{id:string;expected:string;verdict:string}[]};
type Report = {at:string;runs:Record<string,Run>};

function download(rows:Trace[]) {
  const lines = ["Code,Verdict,Provider,Fallback,Disagreement,Milliseconds,Rules",
    ...rows.map(r=>[r.code,r.verdict,r.provider,r.fallback,r.disagreement,r.ms,r.rules.join(" ")].join(","))];
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([lines.join("\n")],{type:"text/csv"}));
  a.download="ashwas-activity.csv";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}

export default function AIReport({admin=false}:{admin?:boolean}) {
  const [reports,setReports]=useState<Report[]>();
  const [rows,setRows]=useState<Trace[]>([]);
  const [filters,setFilters]=useState<Record<string,string>>({});
  const [error,setError]=useState("");
  useEffect(()=>{
    api<Report[]>(admin?"/admin/ai":"/demo/ai-report").then(setReports,()=>setError("Report unavailable."));
    if(admin) api<Trace[]>("/admin/activity").then(setRows,()=>setError("Sign in as an administrator to view activity."));
  },[admin]);
  const keys=["verdict","provider","fallback","disagreement"] as const;
  const visible=rows.filter(r=>keys.every(k=>!filters[k]||String(r[k])===filters[k]));
  return <main id="main" className="mx-auto max-w-5xl space-y-6 px-5 py-10 text-ink">
    <a className="underline" href={admin?"/admin":"/try"}>← Ashwas</a>
    <h1 className="font-display text-[32px] font-bold">Case library report</h1>
    <AIStatus />
    <p>{error || (!reports?"Loading…":!reports.length?"No evaluation yet":new Date(reports[0].at).toLocaleString())}</p>
    <p>Unreviewed teaching and synthetic SMS variants. Agreement measures the rules against expected labels. Mixed results include offline reads. These are not patient outcomes.</p>
    <div className="grid gap-4 md:grid-cols-2">{Object.entries(reports?.[0]?.runs??{}).map(([name,r])=>
      <section key={name} className="space-y-3 rounded-2xl border border-ink/15 bg-white p-5">
        <h2 className="font-bold">{name}</h2>
        <p>{r.total} messages · {r.families} source cases</p>
        <p className="font-display text-2xl">RED recall {r.red-r.red_misses.length}/{r.red}</p>
        <p>{r.red_misses.length>0 && "Release blocked · "}{r.red_misses.join(", ")}</p>
        <p>{r.agreement}/{r.total} verdicts matched · {r.over}/{r.green} GREEN marked AMBER</p>
        <p>{r.total-r.fallback} model reads · {r.fallback} offline reads · {r.blocked} blocked replies · median {r.median_ms.toFixed(2)} ms</p>
        <details><summary>Field matches including absent fields</summary>{Object.entries(r.fields).map(([k,n])=><p key={k}>{k} · {n}/{r.total}</p>)}</details>
        <table className="w-full text-left text-sm"><caption>Verdict misses · {r.misses.length}</caption><tbody>{r.misses.map(m=><tr key={m.id}><td><details><summary>{m.id} · {m.expected} → {m.verdict}</summary><pre className="whitespace-pre-wrap break-all">{JSON.stringify(m,null,2)}</pre></details></td></tr>)}</tbody></table>
      </section>)}</div>
    <h2 className="font-display text-xl font-semibold">Verdict agreement over time</h2>
    {reports?.map(s=>Object.entries(s.runs).map(([name,r])=><div key={s.at+name} className="flex flex-wrap items-center gap-3 text-sm">
      {new Date(s.at).toLocaleString()} · {name}<meter max={r.total} value={r.agreement}/>{r.agreement}/{r.total}</div>))}
    {admin && <section className="space-y-4"><h2 className="font-display text-xl font-bold">AI activity</h2>
      <div className="flex flex-wrap gap-3">{keys.map(k=><label key={k}>{k} <select className="rounded border p-1" onChange={e=>setFilters({...filters,[k]:e.target.value})}><option value="">All</option>
        {Array.from(new Set(rows.map(r=>String(r[k])))).map(v=><option key={v}>{v}</option>)}</select></label>)}
        <button className="underline" onClick={()=>download(visible)}>Export CSV</button></div>
      {visible.map(r=><article key={r.code}>{r.code} · {r.verdict} · {r.provider}<Decision trace={r}/></article>)}
    </section>}
  </main>;
}
