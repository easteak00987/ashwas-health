import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Ashwas Doctor",
  description: "Review queue for MBBS doctors: AMBER cases, the rule that fired, the guideline and the AI draft, with approve, edit and escalate.",
  robots: { index: false, follow: false },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
