import type { Metadata } from "next";
import { RfqPage } from "@/components/org-trade";
export const metadata: Metadata = { title: "Request for quotation", robots: { index: false } };
export default async function Page({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ org?: string }> }) { return <RfqPage id={(await params).id} org={(await searchParams).org} />; }
