export async function GET() {
  const target = process.env.CARRIER_WEB_URL;
  let ready = false;
  if (target) {
    try {
      const r = await fetch(new URL("/status", target), {
        cache: "no-store", redirect: "error", signal: AbortSignal.timeout(8000),
        headers: { "X-Ashwas-Mode": "carrier" },
      });
      const info = r.ok && await r.json();
      ready = !!info && info.restricted_testing === true && info.applink === "live" &&
        info.database === "ok" && info.database_engine === "postgresql";
    } catch { /* Keep the visitor in demo if the carrier API cannot respond. */ }
  }
  return new Response(null, { status: ready ? 204 : 503, headers: { "Cache-Control": "no-store" } });
}
