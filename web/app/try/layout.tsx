import type { Metadata } from "next";
import { Analytics } from "@/components/Analytics";
import { PageFade } from "@/components/PageFade";

export const metadata: Metadata = {
  title: "Try it",
  description: "Send a case from a button phone and see what Ashwas replies. A sandbox: nothing here reaches a real patient.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <PageFade>
      {children}
      <Analytics />
    </PageFade>
  );
}
