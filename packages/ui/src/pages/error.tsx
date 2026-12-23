"use client";
export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return <div className="wrap max-w-2xl py-16" role="alert"><h1>This page did not load</h1><p className="mt-3 text-soft">The problem is on our side or with the connection. Your saved work is safe.</p>{error.digest && <p className="mt-2 text-soft">Reference: {error.digest}</p>}<button type="button" className="btn btn-main mt-6" onClick={reset}>Try again</button></div>;
}
