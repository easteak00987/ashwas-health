import type { MetadataRoute } from "next";

const SITE = process.env.SITE_URL || "http://localhost:3000";

// Public pages only; the dashboard, family view, admin and referral links are never listed.
export default function sitemap(): MetadataRoute.Sitemap {
  return ["", "/try", "/privacy", "/terms", "/contact"].map((path) => ({ url: `${SITE}${path}`, changeFrequency: "monthly" }));
}
