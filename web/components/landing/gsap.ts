// GSAP and ScrollTrigger only drive below-the-fold effects, so they load after first paint instead of with the page.
export const loadGsap = () =>
  Promise.all([import("gsap"), import("gsap/ScrollTrigger")]).then(([g, s]) => {
    g.default.registerPlugin(s.ScrollTrigger);
    return { gsap: g.default, ScrollTrigger: s.ScrollTrigger };
  });
