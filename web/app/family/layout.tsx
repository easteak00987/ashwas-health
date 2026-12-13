import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Kemon Achen family view",
  description: "How your parent is doing: doses taken this week, check-ins, readings and the weekly summary.",
  robots: { index: false, follow: false },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
