"use client";

import { useRouter } from "next/navigation";
import { AppHeader } from "@/components/AppHeader";
import { SignIn } from "@/components/SignIn";
import { post } from "@/lib/api";

/** What /admin shows when the server found no admin session: a sign-in form, or "not an admin". No admin data is loaded. */
export function AdminGate({ signedIn }: { signedIn: boolean }) {
  const router = useRouter();
  return (
    <>
      <AppHeader />
      {signedIn ? (
        <main id="main" className="mx-auto w-full max-w-md flex-1 px-5 py-16">
          <h1 className="font-display text-[32px] font-bold tracking-tight">Ashwas admin</h1>
          <p className="mt-3 text-muted">This account is not an admin.</p>
          <button onClick={() => post("/auth/logout").then(() => router.refresh())} className="mt-6 min-h-11 whitespace-nowrap rounded-[10px] border border-line px-4 text-sm">Sign out</button>
        </main>
      ) : (
        <SignIn title="Ashwas admin" intro="Sign in with the admin mobile number." onDone={() => router.refresh()} />
      )}
    </>
  );
}
