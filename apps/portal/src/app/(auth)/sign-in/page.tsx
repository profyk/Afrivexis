import { Suspense } from "react";
import type { Metadata } from "next";
import { AuthBox, SignIn } from "@afrivexis/ui/auth";
export const metadata: Metadata = { title: "Sign in", robots: { index: false } };
export default function Page() { return <AuthBox title="Welcome back" intro="Sign in to post, answer people and see what is waiting for you."><Suspense><SignIn /></Suspense></AuthBox>; }
