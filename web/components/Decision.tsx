"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export type Trace = {
  code:string; verdict:string; sms:string; provider:string; model:string; prompt:string;
  fallback:boolean; disagreement:boolean; examples:string[]; ms:number;
  extraction:unknown; offline:unknown; rules:string[]; checker:unknown; reply:string;
  passages: {quote:string; citation:string; id:string; rules:string[]}[];
};

export function AIStatus() {
  const [label,setLabel] = useState("Checking AI…");
  useEffect(()=>{
    api<{ai:string;ai_model:string;ai_free:boolean}>("/status").then(s =>
      setLabel(s.ai==="live" ? s.ai_model + (s.ai_free ? " (free tier)" : "") : "offline reader"),
      ()=>setLabel("unavailable"));
  },[]);
  return <span>AI: {label}</span>;
}

export function Decision({trace, message}:{trace?:Trace|null; message?:string}) {
  const code = message?.match(/Ashwas ([A-Z]{5,12}):/)?.[1];
  const [loaded,setLoaded] = useState<Trace|null>();
  const data = trace || loaded;
  if (!trace && !code) return null;
  return <details className="my-2 rounded-xl border border-ink/15 bg-white p-3 text-left text-[13px] leading-relaxed text-ink [overflow-wrap:anywhere]"
    onToggle={e=>{if(e.currentTarget.open && code && !data) api<Trace|null>("/demo/decision/"+code).then(setLoaded,()=>setLoaded(null));}}>
    <summary className="cursor-pointer font-semibold">{message?"See how":"How"} Ashwas decided</summary>
    {data ? <div className="mt-3 space-y-2">
      <strong>1 · Read · {data.provider} · {data.ms} ms</strong>
      <p>{data.sms}</p>
      <p>{data.model} {data.prompt} {data.fallback && " · Fallback used"} {data.disagreement && " · Readers differ"}</p>
      <p>Case library examples · {data.examples.join(", ") || "None"}</p>
      <details><summary>Extracted fields and offline comparison</summary>
        <pre className="whitespace-pre-wrap">{JSON.stringify({extracted:data.extraction,offline:data.offline},null,2)}</pre></details>
      <strong>2 · Rules · {data.verdict}</strong><p>{data.rules.join(", ") || "No rule fired"}</p>
      {data.passages.map(p=><blockquote key={p.id}>“{p.quote}” · {p.citation} · {p.rules.join(", ")}</blockquote>)}
      <strong>3 · Check</strong><pre className="whitespace-pre-wrap">{JSON.stringify(data.checker,null,2) || "Pending"}</pre>
      <strong>4 · Reply or draft</strong><p>{data.reply}</p>
    </div> : loaded===null ? "Trace unavailable" : "Loading…"}
  </details>;
}
