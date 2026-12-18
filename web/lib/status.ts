import { useEffect, useState } from "react";
import { api, type Status } from "./api";

/** Backend /status (public, no data): environment, AI and Applink modes, rule-set version. null while loading. */
export function useStatus() {
  const [status, setStatus] = useState<Status | null>(null);
  const [down, setDown] = useState(false);
  useEffect(() => {
    api<Status>("/status").then(setStatus, () => setDown(true));
  }, []);
  const demoEnabled = status?.env === "sandbox" && status.applink === "mock" && status.restricted_testing === false;
  return { status, down, demoEnabled };
}

// The USSD code comes from Applink; the sandbox uses a stand-in.
export const USSD_CODE = process.env.NEXT_PUBLIC_USSD_CODE || "*213#";
// Where the public site sends people to try Ashwas when it runs in production.
export const SANDBOX_URL = process.env.NEXT_PUBLIC_SANDBOX_URL || "";
