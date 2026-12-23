import { Suspense } from "react";
import type { Metadata } from "next";
import { PostSomething } from "@/components/portal";
export const metadata: Metadata = { title: "Post something", robots: { index: false } };
export default function Page() { return <Suspense><PostSomething /></Suspense>; }
