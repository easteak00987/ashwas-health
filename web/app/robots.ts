import type { MetadataRoute } from "next";

const SITE = process.env.SITE_URL || "http://localhost:3000";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/", disallow: ["/doctor", "/vd", "/family", "/patient", "/admin", "/r/", "/api/"] },
    sitemap: `${SITE}/sitemap.xml`,
  };
}
