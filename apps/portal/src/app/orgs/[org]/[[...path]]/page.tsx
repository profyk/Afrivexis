import type { Metadata } from "next";
import { OrgPage } from "@/components/org";
export const metadata: Metadata = { title: "Workspace", robots: { index: false } };
export default async function Page({ params }: { params: Promise<{ org: string; path?: string[] }> }) { return <OrgPage path={(await params).path ?? []} />; }
