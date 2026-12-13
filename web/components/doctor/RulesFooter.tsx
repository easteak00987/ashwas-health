import type { Status } from "@/lib/api";

/** Doctor area only: who is responsible, and which rule set is running. */
export function RulesFooter({ status }: { status: Status | null }) {
  return (
    <footer className="border-t border-line px-5 py-4 text-center text-[13px] text-muted">
      Ashwas is decision support. The reviewing doctor is responsible for every prescription.
      {status && <span className="code ml-2 whitespace-nowrap">Clinical rules v{status.rules_version}</span>}
    </footer>
  );
}
