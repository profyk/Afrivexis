import { Article, articleMeta } from "@afrivexis/ui/article";
type P = { params: Promise<{ slug: string }> };
export const generateMetadata = async ({ params }: P) => articleMeta("page", (await params).slug);
export default async function Page({ params }: P) { return <Article kind="page" slug={(await params).slug} />; }
