import type { MetadataRoute } from "next";
import { headers } from "next/headers";
import { placeOf } from "@/lib/places";
import { INDEX, SITE } from "@/lib/env";
export default async function robots(): Promise<MetadataRoute.Robots> {
  if (!INDEX || placeOf((await headers()).get("host")) !== "site") return { rules: { userAgent: "*", disallow: "/" } };
  return { rules: { userAgent: "*", allow: "/", disallow: ["/account", "/orgs", "/messages", "/admin", "/rfqs", "/people", "/welcome", "/auth", "/sign-in", "/reset-password", "/invite"] }, sitemap: `${SITE}/sitemap.xml` };
}
