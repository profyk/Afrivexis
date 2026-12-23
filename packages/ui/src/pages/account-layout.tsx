import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AccountShell } from "../account";
export const metadata: Metadata = { title: "Your account", robots: { index: false } };
export default function Layout({ children }: { children: ReactNode }) { return <AccountShell>{children}</AccountShell>; }
