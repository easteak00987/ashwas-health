import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Admin",
  description: "Approve doctor accounts and read the audit log.",
  robots: { index: false, follow: false },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
