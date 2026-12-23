import { Suspense } from "react";
import type { Metadata } from "next";
import { MyPosts } from "@/components/portal";
export const metadata: Metadata = { title: "My posts", robots: { index: false } };
export default function Page() { return <Suspense><MyPosts /></Suspense>; }
