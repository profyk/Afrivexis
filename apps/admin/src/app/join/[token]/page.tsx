import type { Metadata } from "next";
import { Join } from "@/components/join";
export const metadata: Metadata = { title: "Join the Afrivexis team", robots: { index: false }, referrer: "no-referrer" };
export default async function Page({ params }: { params: Promise<{ token: string }> }) { return <Join token={(await params).token} />; }
