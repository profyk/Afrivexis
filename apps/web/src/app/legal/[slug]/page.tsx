import { Article, articleMeta } from "@afrivexis/ui/article";
type P = { params: Promise<{ slug: string }>; searchParams: Promise<{ version?: string }> };
export const generateMetadata = async ({ params }: P) => articleMeta("legal", (await params).slug);
export default async function Page({ params, searchParams }: P) { return <Article kind="legal" slug={(await params).slug} version={(await searchParams).version} />; }
