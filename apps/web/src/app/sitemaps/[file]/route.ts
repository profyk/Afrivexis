import type { Row } from "@afrivexis/shared";
import { SITE } from "@afrivexis/ui/lib/env";
import { maybe, meta } from "@afrivexis/ui/lib/server";
import { pages } from "@/lib/sitemap";
export const dynamic = "force-dynamic";
const FIXED: [string, string?][] = [["/"], ["/feed", "feed"], ["/opportunities"], ["/companies", "companies"], ["/products", "companies"], ["/transport", "transport"], ["/transport/rules", "transport"], ["/mining-oil-gas", "extractives"], ["/mining-oil-gas/rules", "extractives"], ["/farmers", "farming"], ["/farmers/rules", "farming"], ["/minerals", "minerals"], ["/minerals/found", "minerals"], ["/credit", "credit"], ["/trade", "trade_rules"], ["/project", "business_matching"], ["/sectors", "sector_pages"], ["/start"], ["/learn"], ["/money"], ["/gaps", "gaps"], ["/guides", "research"], ["/youth", "youth"], ["/future"], ["/investment", "investor_directory"], ["/news", "stories"], ["/work", "showcases"], ["/campaigns", "campaigns"], ["/countries", "country_figures"], ["/readiness", "readiness"], ["/events", "events"], ["/verification"], ["/safety"], ["/sources"], ["/results", "results"], ["/help"], ["/legal"], ["/pricing"]];
export async function GET(_: Request, { params }: { params: Promise<{ file: string }> }) {
  const { file } = await params;
  if (file === "main.xml") {
    const m = await meta(), gaps = m.features.gaps ? await maybe<Row[]>("/gaps", []) : [], projects: Row[] = m.features.business_matching ? (await maybe<Row>("/supply-lists", { lists: [] })).lists : [], sectors: Row[] = m.features.sector_pages ? m.sectors.filter((s: Row) => !s.parent_id) : [];
    return pages([...FIXED.filter(([, f]) => !f || m.features[f]).map(([u]) => ({ url: SITE + u })), ...sectors.map((s) => ({ url: `${SITE}/sectors/${s.code}` })), ...projects.map((x) => ({ url: `${SITE}/project/${x.code}` })), ...gaps.map((g) => ({ url: `${SITE}/gaps/${g.slug}` }))]);
  }
  const part = /^(opportunities|companies|products|content|stories|showcases|transport|extractives|farmers|minerals|credit)-(\d{1,5})\.xml$/.exec(file), rows = part ? await maybe<Row[]>(`/meta/sitemap/${part[1]}?part=${part[2]}`, []) : [];
  return rows.length ? pages(rows.map((r) => ({ url: SITE + r.path, changed: r.changed }))) : new Response("Not found", { status: 404 });
}
