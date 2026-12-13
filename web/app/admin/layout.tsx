import type { Metadata } from "next";
import { AdminGate } from "@/components/AdminGate";
import { currentUser } from "@/lib/session";

export const metadata: Metadata = {
  title: "Admin",
  description: "Approve doctor accounts and read the audit log.",
  robots: { index: false, follow: false },
};

// Checked on the server for every request: without an admin session the admin page is never sent.
export default async function Layout({ children }: { children: React.ReactNode }) {
  const me = await currentUser();
  if (me?.role !== "admin" || me.status !== "approved") return <AdminGate signedIn={!!me} />;
  return children;
}
