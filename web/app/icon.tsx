import { ImageResponse } from "next/og";

export const size = { width: 64, height: 64 };
export const contentType = "image/png";

// The Ashwas mark: the brand-green tile with the "A" and the lime accent dot used on the hero.
export default function Icon() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", background: "#0f5a47", borderRadius: 14, position: "relative" }}>
        <span style={{ color: "#f5f2ea", fontSize: 44, fontWeight: 700, lineHeight: 1 }}>A</span>
        <span style={{ position: "absolute", right: 10, bottom: 10, width: 10, height: 10, borderRadius: 5, background: "#c9f25c" }} />
      </div>
    ),
    size,
  );
}
