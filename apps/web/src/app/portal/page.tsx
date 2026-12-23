import { Suspense } from "react";
import type { Metadata } from "next";
import { PortalHome } from "@/components/portal";
export const metadata: Metadata = { title: "Merchant portal", robots: { index: false } };
export default function Page() { return <Suspense><PortalHome /></Suspense>; }
