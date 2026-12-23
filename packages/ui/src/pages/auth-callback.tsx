import type { Metadata } from "next";
import { AuthBox, Returned } from "../auth";
export const metadata: Metadata = { title: "Signing in", robots: { index: false }, referrer: "no-referrer" };
export default function Page() { return <AuthBox title="Signing you in"><Returned /></AuthBox>; }
