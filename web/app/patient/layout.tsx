import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Kemon Achen: my medicines",
  description: "Your medicines today, mark a dose taken, say how you feel and enter BP or sugar. The same as replying to the SMS.",
  robots: { index: false, follow: false },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
