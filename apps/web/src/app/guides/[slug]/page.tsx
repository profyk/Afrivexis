import { notFound } from "next/navigation";
import { Article, articleMeta } from "@afrivexis/ui/article";
import { maybe } from "@afrivexis/ui/lib/server";
type P = { params: Promise<{ slug: string }> };
/** Country and sector articles live beside the guides. */
async function kindOf(slug: string) {
  for (const k of ["guide", "country", "sector"]) if (await maybe(`/content/${k}/${encodeURIComponent(slug)}`, null)) return k;
  notFound();
}
export const generateMetadata = async ({ params }: P) => { const { slug } = await params; return articleMeta(await kindOf(slug), slug); };
export default async function Page({ params }: P) { const { slug } = await params; return <Article kind={await kindOf(slug)} slug={slug} />; }
