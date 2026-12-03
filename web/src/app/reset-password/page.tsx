"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import AuthCard from "@/components/AuthCard";
import { btn, ErrorNote, input } from "@/components/ui";
import { api, ApiError, json } from "@/lib/api";

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const router = useRouter();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (password !== again) {
      setError("The two passwords are not the same.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api("/api/auth/reset", json("POST", { token, password }), false);
      router.push("/login?reason=reset");
    } catch (err) {
      setError((err as ApiError).message);
      setBusy(false);
    }
  }

  if (!token) return <ErrorNote message="This link has no reset token. Open the link from the email again." />;

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <label className="text-sm font-medium">
        New password (10 to 72 characters)
        <input
          type="password"
          required
          minLength={10}
          maxLength={72}
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className={`${input} mt-1`}
        />
      </label>
      <label className="text-sm font-medium">
        New password again
        <input
          type="password"
          required
          autoComplete="new-password"
          value={again}
          onChange={(e) => setAgain(e.target.value)}
          className={`${input} mt-1`}
        />
      </label>
      <ErrorNote message={error} />
      <button type="submit" className={btn.primary} disabled={busy}>
        Set the new password
      </button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthCard title="Set a new password">
      <Suspense fallback={null}>
        <ResetForm />
      </Suspense>
      <Link href="/login" className="mt-4 block text-center text-sm text-brand hover:underline">
        Back to log in
      </Link>
    </AuthCard>
  );
}
