import type { ReactNode } from "react";
import { OrgFrame } from "@/components/org";
export default async function Layout({ params, children }: { params: Promise<{ org: string }>; children: ReactNode }) { return <OrgFrame org={(await params).org}>{children}</OrgFrame>; }
