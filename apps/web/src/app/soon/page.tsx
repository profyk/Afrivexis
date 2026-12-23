import type { Metadata } from "next";
import Link from "@/components/link";
export const metadata: Metadata = { title: "Opening soon", robots: { index: false } };
export default function Soon() {
  return <div className="wrap max-w-2xl py-16"><h1>This part opens soon</h1><p className="mt-3 text-soft">It needs live information and accounts, which are not switched on yet.</p><div className="mt-6 flex flex-wrap gap-3"><Link className="btn btn-main" href="/">Go to the home page</Link><Link className="btn btn-line" href="/about">About Afrivexis</Link></div></div>;
}
