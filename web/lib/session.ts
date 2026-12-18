import { cookies } from "next/headers";
import type { Me } from "@/lib/api";

const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8360";

/** The signed-in account, checked by the backend on the server before any page data is sent. */
export async function currentUser(): Promise<Me | null> {
  const jar = await cookies();
  const live = jar.get("ashwas_mode")?.value === "carrier";
  const target = live ? process.env.CARRIER_WEB_URL : backend;
  if (!target) return null;
  const name = live ? "ashwas_carrier_session" : "ashwas_session";
  const token = jar.get(name)?.value;
  if (!token) return null;
  try {
    const r = await fetch(`${target}/auth/me`, { headers: { cookie: `${name}=${token}` }, cache: "no-store" });
    return r.ok ? ((await r.json()) as Me) : null;
  } catch {
    return null;
  }
}
