import { Article, articleMeta } from "@afrivexis/ui/article";
type P = { params: Promise<{ slug: string }> };
export const generateMetadata = async ({ params }: P) => articleMeta("report", (await params).slug);
export default async function Page({ params }: P) { return <Article kind="report" slug={(await params).slug} />; }
