import type { Metadata } from "next";
import { OrgArea } from "@/components/org";
export const metadata: Metadata = { title: "Workspace", robots: { index: false } };
export default async function Page({ params }: { params: Promise<{ org: string; path?: string[] }> }) { const { org, path } = await params; return <OrgArea org={org} path={path ?? []} />; }
