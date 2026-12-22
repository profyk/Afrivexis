import type { Metadata } from "next";
import { AuthBox, Welcome } from "@/components/auth";
export const metadata: Metadata = { title: "Welcome", robots: { index: false } };
export default function Page() { return <AuthBox title="Welcome to Afrivexis" intro="A few answers help us show what fits you. You can change them later."><Welcome /></AuthBox>; }
