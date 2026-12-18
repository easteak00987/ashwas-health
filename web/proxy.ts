import { NextRequest, NextResponse } from "next/server";

export const config = { matcher: "/api/:path*" };

export function proxy(req: NextRequest) {
  const live = req.cookies.get("ashwas_mode")?.value === "carrier";
  const mode = live ? "carrier" : "demo";
  const view = req.headers.get("x-ashwas-view");
  const target = process.env.CARRIER_WEB_URL;
  const reject = (detail: string) => NextResponse.json({ detail }, { status: 409 });
  if (view && view !== mode) return reject("Mode changed in another tab. Reload this page.");
  if (live && !target) return reject("Carrier service unavailable. Switch to Demo.");
  const path = req.nextUrl.pathname.slice(4);
  if (live && (view !== mode || !/^\/(status|auth|account|admin|audit|kemon|patient|cases|vd|signals|followups|r)(\/|$)/.test(path))) {
    return reject("Unavailable in carrier testing.");
  }
  const headers = new Headers(req.headers);
  headers.delete("x-ashwas-mode");
  if (target) headers.set("x-ashwas-mode", mode);
  const allowed = live ? ["ashwas_carrier_session"] : ["ashwas_session", "ashwas_demo"];
  headers.set("cookie", allowed.flatMap(name => {
    const value = req.cookies.get(name)?.value;
    return value ? [name + "=" + encodeURIComponent(value)] : [];
  }).join("; "));
  const options = { request: { headers } };
  if (!live) return NextResponse.next(options);
  const url = new URL(target!);
  url.pathname = path;
  url.search = req.nextUrl.search;
  return NextResponse.rewrite(url, options);
}
