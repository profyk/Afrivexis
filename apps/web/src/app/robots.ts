import type { MetadataRoute } from "next";
import { INDEX, SITE } from "@afrivexis/ui/lib/env";
export default function robots(): MetadataRoute.Robots {
  if (!INDEX) return { rules: { userAgent: "*", disallow: "/" } };
  // Open to search engines and to AI assistants alike, so people who ask elsewhere find us. Pages of members stay closed. See also llms.txt.
  return { rules: { userAgent: "*", allow: "/", disallow: ["/account", "/orgs", "/messages", "/admin", "/rfqs", "/people", "/welcome", "/auth", "/sign-in", "/reset-password", "/invite"] }, sitemap: `${SITE}/sitemap.xml` };
}
