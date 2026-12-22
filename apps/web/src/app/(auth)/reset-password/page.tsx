import { Suspense } from "react";
import type { Metadata } from "next";
import { AuthBox, ResetPassword } from "@/components/auth";
export const metadata: Metadata = { title: "Reset your password", robots: { index: false } };
export default function Page() { return <AuthBox title="Reset your password"><Suspense><ResetPassword /></Suspense></AuthBox>; }
