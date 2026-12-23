import type { Metadata } from "next";
import { guide } from "@afrivexis/ui/lib/minerals";
import { NewReport } from "../../../components/credit";
import { KIND } from "../../../components/credit-words";
export const metadata: Metadata = { title: "Write my report", robots: { index: false } };
export default async function Page({ searchParams }: { searchParams: Promise<{ kind?: string }> }) { const { kind } = await searchParams; return <NewReport start={kind && kind in KIND ? kind : undefined} minerals={(await guide()).minerals.map(({ slug, name }) => ({ slug, name }))} />; }
