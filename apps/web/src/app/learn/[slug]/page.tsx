import { Article, articleMeta } from "@afrivexis/ui/article";
import { LessonDone } from "@/components/lesson-done";
type P = { params: Promise<{ slug: string }> };
export const generateMetadata = async ({ params }: P) => articleMeta("lesson", (await params).slug);
export default async function Page({ params }: P) { return <Article kind="lesson" slug={(await params).slug}>{(a) => <LessonDone id={a.id} done={a.completed} />}</Article>; }
