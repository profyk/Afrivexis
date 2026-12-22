import type { Metadata } from "next";
import { Chat } from "@/components/social";
export const metadata: Metadata = { title: "Messages", robots: { index: false } };
export default async function Page({ params }: { params: Promise<{ id: string }> }) { return <Chat id={(await params).id} />; }
