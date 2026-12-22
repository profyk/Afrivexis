import type { Metadata } from "next";
import { AuthBox, Invitation } from "@/components/auth";
export const metadata: Metadata = { title: "Invitation", robots: { index: false }, referrer: "no-referrer" };
export default async function Page({ params }: { params: Promise<{ token: string }> }) { return <AuthBox title="You are invited to join a team"><Invitation token={(await params).token} /></AuthBox>; }
