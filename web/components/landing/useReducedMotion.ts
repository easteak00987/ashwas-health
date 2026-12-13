import { useSyncExternalStore } from "react";

const QUERY = "(prefers-reduced-motion: reduce)";
const subscribe = (on: () => void) => {
  const q = window.matchMedia(QUERY);
  q.addEventListener("change", on);
  return () => q.removeEventListener("change", on);
};

export function useReducedMotion(): boolean {
  return useSyncExternalStore(subscribe, () => window.matchMedia(QUERY).matches, () => false);
}
