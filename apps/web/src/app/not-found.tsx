import Link from "@/components/link";
export default function NotFound() {
  return <div className="wrap max-w-2xl py-16"><h1>We could not find that page</h1><p className="mt-3 text-soft">It may have moved, closed, or not be open yet.</p><div className="mt-6 flex flex-wrap gap-3"><Link className="btn btn-main" href="/opportunities">Search opportunities</Link><Link className="btn btn-line" href="/">Go to the home page</Link></div></div>;
}
