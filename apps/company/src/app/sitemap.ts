import type { MetadataRoute } from "next";
import type { Row } from "@afrivexis/shared";
import { COMPANY } from "@afrivexis/ui/lib/env";
import { meta, site } from "@afrivexis/ui/lib/server";

export const dynamic = "force-dynamic";

/** The last part names the feature that must be switched on. */
const PAGES: [string, string?][] = [
  ["/"], ["/about"], ["/about/founder"], ["/solutions"], ["/africa"], ["/investors"], ["/partners"], ["/offices"], ["/contact"],
  ["/governments", "official_publishers"], ["/institutions"], ["/sell-to-africa", "international_sellers"],
];

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const [{ features }, { pages }] = await Promise.all([meta(), site()]);
  const fixed = PAGES.filter(([, feature]) => !feature || features[feature]).map(([path]) => path);
  return [...fixed, ...pages.map((p: Row) => `/p/${p.slug}`)].map((path) => ({ url: COMPANY + path }));
}
