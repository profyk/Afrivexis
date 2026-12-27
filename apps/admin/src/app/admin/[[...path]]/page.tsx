import type { Metadata } from "next";
import { AdminPage } from "@/components/admin";
export const metadata: Metadata = { title: "Admin panel", robots: { index: false, follow: false } };
export default async function Page({ params }: { params: Promise<{ path?: string[] }> }) { return <AdminPage path={(await params).path ?? []} />; }
