import type { ReactNode } from "react";
import { Quilt } from "@/components/quilt";
/** Signing in, joining and answering an invitation: the form on one side, the quilt on the other. */
export default function Layout({ children }: { children: ReactNode }) { return <Quilt>{children}</Quilt>; }
