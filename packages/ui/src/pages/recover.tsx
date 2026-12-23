import type { Metadata } from "next";
import { AuthBox } from "../auth";
import { Recover } from "../security";
export const metadata: Metadata = { title: "Lost your phone?", robots: { index: false } };
export default function Page() { return <AuthBox title="Lost your phone?" intro="A recovery code removes the old phone from your account. Then you set up your new one."><Recover /></AuthBox>; }
