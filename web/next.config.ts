import type { NextConfig } from "next";

const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8360";

const dev = process.env.NODE_ENV !== "production";
// Cloudflare Turnstile is allowed only when its site key is set.
const cf = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY ? " https://challenges.cloudflare.com" : "";
// Cookieless analytics and error reports, each allowed only when configured.
const plausible = process.env.NEXT_PUBLIC_PLAUSIBLE_DOMAIN ? " https://plausible.io" : "";
const sentry = process.env.NEXT_PUBLIC_SENTRY_DSN ? ` ${new URL(process.env.NEXT_PUBLIC_SENTRY_DSN).origin}` : "";
// Next inlines small scripts and styles, so 'unsafe-inline' stays until nonces are wired in; everything else is same-origin.
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}${cf}${plausible}`,
  `frame-src${cf || " 'none'"}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  `connect-src 'self'${cf}${plausible}${sentry}`,
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains; preload" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  output: "standalone",
  async redirects() {
    return [{ source: "/phone", destination: "/try", permanent: true }];
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  turbopack: {
    root: __dirname,
    rules: { "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" } },
  },
  // The browser talks to /api/*; Next forwards it to the FastAPI backend, so no CORS setup is needed.
  async rewrites() {
    const live = process.env.LIVE_BACKEND_URL; // the server on the real Applink network; its callbacks arrive here
    return [
      { source: "/api/:path*", destination: `${backend}/:path*` },
      ...(live ? [{ source: "/live-api/applink/:path*", destination: `${live}/applink/:path*` }] : []),
    ];
  },
};

export default nextConfig;
