import type { Metadata } from "next";
import { HelpPage } from "../support";
export const metadata: Metadata = { title: "Your question", robots: { index: false }, referrer: "no-referrer" };
export default async function Page({ params }: { params: Promise<{ id: string }> }) { return <HelpPage id={(await params).id} />; }
