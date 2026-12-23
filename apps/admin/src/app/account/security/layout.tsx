import type { ReactNode } from "react";
import { Gate } from "@/components/gate";
export default function Layout({ children }: { children: ReactNode }) { return <Gate>{children}</Gate>; }
