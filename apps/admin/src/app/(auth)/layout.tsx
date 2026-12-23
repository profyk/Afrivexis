import type { ReactNode } from "react";
import { Door } from "@/components/door";
export default function Layout({ children }: { children: ReactNode }) { return <Door>{children}</Door>; }
