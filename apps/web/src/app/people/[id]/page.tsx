import type { Metadata } from "next";
import { Person } from "@/components/social";
export const metadata: Metadata = { title: "Person", robots: { index: false } };
export default async function Page({ params }: { params: Promise<{ id: string }> }) { return <Person id={(await params).id} />; }
