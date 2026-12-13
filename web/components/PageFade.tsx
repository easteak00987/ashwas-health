import { ViewTransition } from "react";

/** Public pages crossfade into each other on client navigation (styles in globals.css). The dashboard is never wrapped. */
export function PageFade({ children }: { children: React.ReactNode }) {
  return (
    <ViewTransition enter="page-fade" exit="page-fade" default="none">
      {children}
    </ViewTransition>
  );
}
