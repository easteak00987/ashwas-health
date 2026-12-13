"use client";

import { useEffect } from "react";
import { loadGsap } from "./gsap";
import { useReducedMotion } from "./useReducedMotion";

// Lenis on the landing page only, driven by GSAP's ticker so ScrollTrigger stays in sync.
export function SmoothScroll() {
  const reduced = useReducedMotion();
  useEffect(() => {
    if (reduced) return;
    let dead = false;
    let undo = () => {};
    Promise.all([loadGsap(), import("lenis")]).then(([{ gsap, ScrollTrigger }, { default: Lenis }]) => {
      if (dead) return;
      const lenis = new Lenis();
      lenis.on("scroll", ScrollTrigger.update);
      const raf = (t: number) => lenis.raf(t * 1000);
      gsap.ticker.add(raf);
      gsap.ticker.lagSmoothing(0);
      undo = () => {
        gsap.ticker.remove(raf);
        lenis.destroy();
      };
    });
    return () => {
      dead = true;
      undo();
    };
  }, [reduced]);
  return null;
}
