import type { MetadataRoute } from "next";
import { SITE } from "@/lib/env";
export default function robots(): MetadataRoute.Robots {
  if (process.env.NEXT_PUBLIC_INDEX === "off") return { rules: { userAgent: "*", disallow: "/" } };
  return { rules: { userAgent: "*", allow: "/", disallow: ["/account", "/orgs", "/messages", "/admin", "/rfqs", "/people", "/welcome", "/auth", "/sign-in", "/reset-password", "/invite"] }, sitemap: `${SITE}/sitemap.xml` };
}
