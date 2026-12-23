import { Suspense } from "react";
import type { Metadata } from "next";
import { AuthBox, SignIn } from "@afrivexis/ui/auth";
export const metadata: Metadata = { title: "Sign in", robots: { index: false } };
export default function Page() { return <AuthBox title="Sign in" intro="Use the email address you were invited with."><Suspense><SignIn /></Suspense></AuthBox>; }
