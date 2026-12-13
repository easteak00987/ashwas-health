import { cookies } from "next/headers";
import type { Me } from "@/lib/api";

const backend = process.env.BACKEND_URL ?? "http://localhost:8000";

/** The signed-in account, checked by the backend on the server before any page data is sent. */
export async function currentUser(): Promise<Me | null> {
  const token = (await cookies()).get("ashwas_session")?.value;
  if (!token) return null;
  try {
    const r = await fetch(`${backend}/auth/me`, { headers: { cookie: `ashwas_session=${token}` }, cache: "no-store" });
    return r.ok ? ((await r.json()) as Me) : null;
  } catch {
    return null;
  }
}
