"use client";

import Link from "next/link";

export default function Error({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="mx-auto grid min-h-svh w-full max-w-md flex-1 content-center px-5 py-16">
      <h1 className="font-display text-3xl font-bold tracking-tight">Something went wrong.</h1>
      <p className="mt-3 text-muted">This page could not load. Nothing you sent has been lost. Please try again in a moment.</p>
      <div className="mt-6 flex flex-wrap gap-3">
        <button onClick={reset} className="inline-flex min-h-11 items-center whitespace-nowrap rounded-[10px] bg-primary px-5 font-medium text-paper">Try again</button>
        <Link href="/" className="inline-flex min-h-11 items-center whitespace-nowrap rounded-[10px] border border-line px-5">Homepage</Link>
      </div>
    </main>
  );
}
