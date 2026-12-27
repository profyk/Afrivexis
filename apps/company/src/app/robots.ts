import type { MetadataRoute } from "next";
import { COMPANY, INDEX } from "@afrivexis/ui/lib/env";

export default function robots(): MetadataRoute.Robots {
  if (!INDEX) return { rules: { userAgent: "*", disallow: "/" } };
  return { rules: { userAgent: "*", allow: "/" }, sitemap: `${COMPANY}/sitemap.xml` };
}
