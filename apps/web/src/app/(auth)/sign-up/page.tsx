import { Suspense } from "react";
import type { Metadata } from "next";
import { AuthBox, SignUp } from "@/components/auth";
export const metadata: Metadata = { title: "Join free", alternates: { canonical: "/sign-up" } };
export default function Page() { return <AuthBox title="Join free" intro="Get alerts, save listings and work as a team. You need to be 18 or older."><Suspense><SignUp /></Suspense></AuthBox>; }
