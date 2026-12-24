import type { Metadata } from "next";
import { guide } from "@afrivexis/ui/lib/minerals";
import { OneReport } from "../../../../components/credit";
export const metadata: Metadata = { title: "My report", robots: { index: false } };
export default async function Page({ params }: { params: Promise<{ id: string }> }) { return <OneReport id={(await params).id} minerals={(await guide()).minerals.map(({ slug, name }) => ({ slug, name }))} />; }
