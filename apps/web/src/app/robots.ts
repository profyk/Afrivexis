import type { MetadataRoute } from "next";
import { INDEX, SITE } from "@afrivexis/ui/lib/env";
export default function robots(): MetadataRoute.Robots {
  if (!INDEX) return { rules: { userAgent: "*", disallow: "/" } };
  return { rules: { userAgent: "*", allow: "/", disallow: ["/account", "/orgs", "/messages", "/admin", "/rfqs", "/people", "/welcome", "/auth", "/sign-in", "/reset-password", "/invite"] }, sitemap: `${SITE}/sitemap.xml` };
}
