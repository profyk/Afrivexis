import type { Metadata } from "next";
import { Group } from "@/components/social";
export const metadata: Metadata = { title: "Group", robots: { index: false } };
export default async function Page({ params }: { params: Promise<{ slug: string }> }) { return <Group slug={(await params).slug} />; }
