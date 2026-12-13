const NUMBER = /(\b0\d{9,10}\b|\b999\b)/;

/** Phone numbers and 999 in a message become tap-to-call links. */
function withCalls(text: string) {
  return text.split(NUMBER).map((part, i) => (i % 2 ? <a key={i} href={`tel:${part}`} className="underline underline-offset-2">{part}</a> : part));
}

// Incoming = paper on ink; outgoing = ink on primary-soft. Mono, 12px radius, tail on one side.
export function SmsBubble({ text, out, time, flash }: { text: string; out?: boolean; time?: string; flash?: boolean }) {
  const bangla = /[ঀ-৿]/.test(text);
  return (
    <div className={`flex ${out ? "justify-end" : "justify-start"}`}>
      <div
        lang="bn" className={`relative max-w-[88%] rounded-xl px-2.5 py-1.5 text-[12.5px] leading-snug ${bangla ? "font-bangla" : "font-mono"} ${
          out ? "rounded-br-sm bg-primary-soft text-ink" : "rounded-bl-sm bg-ink text-paper"
        }`}
      >
        {flash && <span className="mb-0.5 block text-[10px] font-semibold uppercase tracking-wider text-accent">Flash SMS</span>}
        <p className="whitespace-pre-wrap break-words">{withCalls(text)}</p>
        {time && <span className={`mt-0.5 block text-right text-[10px] ${out ? "text-muted" : "text-paper/60"}`}>{time}</span>}
      </div>
    </div>
  );
}
