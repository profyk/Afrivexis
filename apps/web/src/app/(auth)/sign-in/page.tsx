import { Suspense } from "react";
import type { Metadata } from "next";
import { AuthBox, SignIn } from "@/components/auth";
export const metadata: Metadata = { title: "Sign in", robots: { index: false } };
export default function Page() { return <AuthBox title="Sign in"><Suspense><SignIn /></Suspense></AuthBox>; }
