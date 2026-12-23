import { Suspense } from "react";
import type { Metadata } from "next";
import { NewOrg } from "@/components/org";
export const metadata: Metadata = { title: "Open a merchant account", robots: { index: false } };
export default function Page() { return <Suspense><NewOrg /></Suspense>; }
