import { Suspense } from "react";
import type { Metadata } from "next";
import { AuthBox, ConfirmEmail } from "@/components/auth";
export const metadata: Metadata = { title: "Confirm", robots: { index: false }, referrer: "no-referrer" };
export default function Page() { return <AuthBox title="One more step"><Suspense><ConfirmEmail /></Suspense></AuthBox>; }
