import { ImageResponse } from "next/og";

export const size = { width: 180, height: 180 };
export const contentType = "image/png";

// The Ashwas mark: the brand-green tile with the "A" and the lime accent dot used on the hero.
export default function AppleIcon() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", background: "#0f5a47", borderRadius: 0, position: "relative" }}>
        <span style={{ color: "#f5f2ea", fontSize: 120, fontWeight: 700, lineHeight: 1 }}>A</span>
        <span style={{ position: "absolute", right: 30, bottom: 30, width: 24, height: 24, borderRadius: 12, background: "#c9f25c" }} />
      </div>
    ),
    size,
  );
}
