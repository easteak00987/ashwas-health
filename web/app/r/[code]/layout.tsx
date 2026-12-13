import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Referral",
  description: "Read-only referral summary for the receiving hospital.",
  robots: { index: false, follow: false },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
