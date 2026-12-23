import { Suspense } from "react";
import type { Metadata } from "next";
import { AuthBox, SignUp } from "@afrivexis/ui/auth";
export const metadata: Metadata = { title: "Become a merchant or investor", robots: { index: false } };
export default function Page() { return <AuthBox title="Become a merchant or investor" intro="Free to open. First a few details about you, then about your business."><Suspense><SignUp /></Suspense></AuthBox>; }
