import type { Metadata } from "next";
import { InvestorDesk } from "@/components/org-invest";
export const metadata: Metadata = { title: "Your investor page", robots: { index: false } };
export default function Page() { return <InvestorDesk />; }
