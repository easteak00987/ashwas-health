"use client";

import { useEffect, useRef } from "react";
import { useReducedMotion } from "./useReducedMotion";

// Approximate outline of Bangladesh as [lon, lat]; hand-simplified for a particle silhouette, not for navigation.
const OUTLINE: [number, number][] = [
  [88.43, 26.62], [88.75, 26.3], [89.05, 26.38], [89.35, 26.0], [89.85, 25.95], [89.83, 25.3], [90.4, 25.18], [91.1, 25.2],
  [91.8, 25.15], [92.4, 25.0], [92.3, 24.85], [92.1, 24.4], [91.9, 24.15], [91.6, 24.1], [91.3, 23.95], [91.15, 23.65],
  [91.2, 23.2], [91.4, 23.0], [91.6, 22.95], [91.8, 23.3], [92.0, 23.6], [92.3, 23.7], [92.35, 23.3], [92.55, 22.4],
  [92.65, 21.3], [92.3, 20.65], [92.1, 21.2], [91.95, 21.5], [91.85, 22.2], [91.5, 22.5], [91.2, 22.3], [90.8, 22.0],
  [90.6, 21.85], [90.2, 21.85], [89.8, 21.7], [89.3, 21.65], [89.05, 21.65], [89.05, 22.1], [88.95, 22.6], [88.75, 23.1],
  [88.6, 23.6], [88.75, 24.0], [88.2, 24.45], [88.05, 24.65], [88.3, 25.2], [88.45, 25.5], [88.1, 25.8], [88.25, 26.0],
];
const LON = [88.0, 92.7], LAT = [20.5, 26.7];

function inside(x: number, y: number) {
  let hit = false;
  for (let i = 0, j = OUTLINE.length - 1; i < OUTLINE.length; j = i++) {
    const [xi, yi] = OUTLINE[i], [xj, yj] = OUTLINE[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

type P = { x: number; y: number; tx: number; ty: number; lit: number };

// Particles drift in and settle into the map; a few dots then light up like incoming cases, and it stops.
export function ParticleMap() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const c = canvas.current!;
    const ctx = c.getContext("2d")!;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const W = c.clientWidth, H = c.clientHeight;
    c.width = W * dpr;
    c.height = H * dpr;
    ctx.scale(dpr, dpr);

    const scale = Math.min(W / (LON[1] - LON[0]), H / (LAT[1] - LAT[0]));
    const ox = (W - (LON[1] - LON[0]) * scale) / 2, oy = (H - (LAT[1] - LAT[0]) * scale) / 2;
    const step = 0.075;
    const ps: P[] = [];
    for (let lon = LON[0]; lon < LON[1]; lon += step)
      for (let lat = LAT[0]; lat < LAT[1]; lat += step)
        if (inside(lon, lat)) {
          const tx = ox + (lon - LON[0]) * scale, ty = oy + (LAT[1] - lat) * scale;
          ps.push({ tx, ty, x: reduced ? tx : Math.random() * W, y: reduced ? ty : Math.random() * H, lit: 0 });
        }

    let raf = 0, frame = 0, pulses = 0, running = false;
    const draw = () => {
      ctx.clearRect(0, 0, W, H);
      let moving = false;
      for (const p of ps) {
        p.x += (p.tx - p.x) * 0.06;
        p.y += (p.ty - p.y) * 0.06;
        if (Math.abs(p.tx - p.x) > 0.3) moving = true;
        p.lit = Math.max(0, p.lit - 0.012);
        ctx.fillStyle = p.lit ? `rgba(201,242,92,${0.35 + p.lit * 0.65})` : "rgba(220,235,227,0.75)";
        const r = 1.4 + p.lit * 3;
        ctx.fillRect(p.x - r / 2, p.y - r / 2, r, r);
      }
      frame++;
      if (!moving && frame % 40 === 0 && pulses < 14) {
        ps[Math.floor(Math.random() * ps.length)].lit = 1;
        pulses++;
      }
      const glowing = ps.some((p) => p.lit > 0);
      if (moving || glowing || pulses < 14) raf = requestAnimationFrame(draw);
      else running = false;
    };

    if (reduced) {
      draw();
      return;
    }
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting && !running) {
        running = true;
        raf = requestAnimationFrame(draw);
      } else if (!e.isIntersecting) {
        cancelAnimationFrame(raf);
        running = false;
      }
    }, { threshold: 0.25 });
    io.observe(c);
    return () => {
      io.disconnect();
      cancelAnimationFrame(raf);
    };
  }, [reduced]);

  return <canvas ref={canvas} className="h-[420px] w-full sm:h-[520px]" role="img" aria-label="Map of Bangladesh drawn in dots; a few light up like incoming cases" />;
}
