import { SITE } from "@/lib/env";
import { maybe } from "@/lib/server";
import { index } from "@/lib/sitemap";
export const dynamic = "force-dynamic";
/** One small file that points to the rest, so the list can grow to millions of pages. */
export async function GET() {
  const parts = await maybe<Record<string, number>>("/meta/sitemap", {});
  return index([`${SITE}/sitemaps/main.xml`, ...Object.entries(parts).flatMap(([kind, n]) => Array.from({ length: n }, (_, i) => `${SITE}/sitemaps/${kind}-${i + 1}.xml`))]);
}
