import type { MetadataRoute } from "next";
import type { PageOf } from "@afrivexis/shared";
import { SITE } from "@/lib/env";
import { maybe, meta, NONE } from "@/lib/server";

export const dynamic = "force-dynamic";
const FIXED: [string, string?][] = [["/"], ["/opportunities"], ["/companies", "companies"], ["/sectors", "sector_pages"], ["/start"], ["/learn"], ["/guides", "research"], ["/youth", "youth"], ["/investment", "investor_directory"], ["/campaigns", "campaigns"], ["/countries", "country_figures"], ["/readiness", "readiness"], ["/events", "events"], ["/governments", "official_publishers"], ["/institutions"], ["/about"], ["/verification"], ["/safety"], ["/results", "results"], ["/help"], ["/legal"], ["/pricing"], ["/partners"], ["/offices"], ["/contact"]];
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const m = await meta();
  const many = async (path: string, url: (x: PageOf["items"][number]) => string) => (await Promise.all([1, 2, 3, 4, 5].map((p) => maybe<PageOf>(`${path}${path.includes("?") ? "&" : "?"}size=50&page=${p}`, NONE)))).flatMap((p) => p.items.map((x) => ({ url: SITE + url(x), lastModified: x.updated_at ?? x.last_checked_at ?? x.published_at ?? undefined })));
  const lists = await Promise.all([many("/opportunities", (x) => `/opportunities/${x.id}`), many("/companies", (x) => `/companies/${x.slug}`), many("/content?kind=lesson", (x) => `/learn/${x.slug}`), many("/content?kind=guide", (x) => `/guides/${x.slug}`), many("/content?kind=help", (x) => `/help/${x.slug}`), many("/content?kind=legal", (x) => `/legal/${x.slug}`)]);
  return [...FIXED.filter(([, f]) => !f || m.features[f]).map(([u]) => ({ url: SITE + u })), ...(m.features.sector_pages ? m.sectors.filter((s: PageOf["items"][number]) => !s.parent_id).map((s: PageOf["items"][number]) => ({ url: `${SITE}/sectors/${s.code}` })) : []), ...lists.flat()];
}
