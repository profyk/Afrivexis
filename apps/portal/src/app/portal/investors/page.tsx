import { Suspense } from "react";
import type { Metadata } from "next";
import { InvestorDesk } from "@/components/portal";
export const metadata: Metadata = { title: "Your investor page", robots: { index: false } };
export default function Page() { return <Suspense><InvestorDesk /></Suspense>; }
