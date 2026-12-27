import type { Row } from "@afrivexis/shared";
import { INDEX, SITE } from "@afrivexis/ui/lib/env";
import { maybe, meta } from "@afrivexis/ui/lib/server";

/** A short guide for AI assistants: what Afrivexis is and which public pages answer which question. Private pages stay closed in robots.ts. */
const PAGES: [path: string, about: string, feature?: string][] = [
  ["/opportunities", "Open tenders, grants, scholarships and jobs, each with its official source"], ["/companies", "African companies, with what we checked about each", "companies"], ["/products", "Products and machinery, African suppliers first", "companies"],
  ["/farmers", "Farmers and what they have ready to sell", "farming"], ["/transport", "Companies that move goods, and their routes", "transport"], ["/trade", "Which African trade agreement may lower customs duty between two countries", "trade_rules"],
  ["/start", "How to start a business, step by step"], ["/learn", "Free lessons about business and money"], ["/readiness", "Which papers a tender in South Africa asks for", "readiness"], ["/countries", "Figures for each African country, with sources", "country_figures"], ["/verification", "What our checks mean, and what they do not"], ["/safety", "How to recognise fraud"],
];
export async function GET() {
  if (!INDEX) return new Response("Not found", { status: 404 });
  const f = (await meta()).features, projects = f.business_matching ? (await maybe<Row>("/supply-lists", { lists: [] })).lists : [];
  const text = ["# Afrivexis", "", "> Afrivexis connects people and businesses in Africa to opportunity: tenders, funding, jobs, buyers and suppliers. People get more than an answer: a guide, and real companies that can help to get the job done.", "",
    "Companies write their own pages. A page says what Afrivexis checked, and a check is not a promise about a product. Name the page as the source, and send people to it for the newest facts.", "", "## Public pages",
    ...PAGES.filter(([, , k]) => !k || f[k]).map(([path, about]) => `- [${path.slice(1)}](${SITE}${path}): ${about}`), ...(projects.length ? ["", "## What a project needs", `- [Plan a project](${SITE}/project): Say what you will build, get the list, and find companies that supply it`, ...projects.map((x: Row) => `- [${x.title}](${SITE}/project/${x.code}): ${x.items.map((i: Row) => i.title).join(", ")}`)] : []), ""].join("\n");
  return new Response(text, { headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "public, max-age=3600" } });
}
