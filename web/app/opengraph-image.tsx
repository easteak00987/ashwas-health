import { ImageResponse } from "next/og";

export const alt = "Ashwas: reassurance on any phone. KEMON ACHEN?";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

// Brand fonts fetched at build time; if the network is unavailable the image falls back to the default font.
async function font(family: string, weight: number, italic = false): Promise<ArrayBuffer | null> {
  try {
    const css = await (await fetch(`https://fonts.googleapis.com/css2?family=${family.replaceAll(" ", "+")}:${italic ? "ital,wght@1," : "wght@"}${weight}&display=swap`)).text();
    const url = css.match(/src: url\((.+?)\) format\('(?:opentype|truetype)'\)/)?.[1];
    return url ? await (await fetch(url)).arrayBuffer() : null;
  } catch {
    return null;
  }
}

export default async function OpenGraphImage() {
  const [display, serif, mono] = await Promise.all([font("Inter Tight", 700), font("Instrument Serif", 400, true), font("JetBrains Mono", 700)]);
  const fonts = [
    display && { name: "Display", data: display, weight: 700 as const, style: "normal" as const },
    serif && { name: "Serif", data: serif, weight: 400 as const, style: "italic" as const },
    mono && { name: "Mono", data: mono, weight: 700 as const, style: "normal" as const },
  ].filter((f): f is NonNullable<typeof f> => Boolean(f));
  const tile = (ch: string, accent = false) => (
    <div key={ch + Math.random()} style={{ width: 70, height: 88, display: "flex", alignItems: "center", justifyContent: "center", background: "#18231f", borderRadius: 10, border: "2px solid #23302b", color: accent ? "#c9f25c" : "#f5f2ea", fontFamily: "Mono", fontSize: 52, fontWeight: 700 }}>
      {ch}
    </div>
  );
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "center", padding: "0 80px", background: "#0c1210", color: "#f5f2ea" }}>
        <div style={{ display: "flex", gap: 10 }}>{"KEMON".split("").map((c) => tile(c))}</div>
        <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
          {"ACHEN".split("").map((c) => tile(c))}
          {tile("?", true)}
        </div>
        <div style={{ display: "flex", alignItems: "baseline", marginTop: 48, fontSize: 76, letterSpacing: "-0.02em" }}>
          <span style={{ fontFamily: "Display", fontWeight: 700 }}>Reassurance,</span>
          <span style={{ fontFamily: "Serif", fontStyle: "italic", marginLeft: 20 }}>on any phone.</span>
        </div>
        <div style={{ display: "flex", marginTop: 20, fontSize: 30, color: "rgba(245,242,234,0.7)", fontFamily: "Serif", fontStyle: "italic" }}>Doctor er ashwas, poribarer ashwas.</div>
      </div>
    ),
    { ...size, fonts },
  );
}
