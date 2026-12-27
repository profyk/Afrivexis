import { Suspense } from "react";
import type { Metadata } from "next";
import { ProjectDoor } from "@/components/portal";
export const metadata: Metadata = { title: "Plan a project", robots: { index: false } };
export default function Page() { return <Suspense><ProjectDoor /></Suspense>; }
