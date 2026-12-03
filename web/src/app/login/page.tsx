"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import AuthCard from "@/components/AuthCard";
import { btn, ErrorNote, input } from "@/components/ui";
import { api, ApiError, json } from "@/lib/api";
import { errorText } from "@/lib/text";

function ReasonNote() {
  const reason = useSearchParams().get("reason");
  const text =
    reason === "idle"
      ? errorText("session_expired")
      : reason === "disabled"
        ? errorText("account_disabled")
        : reason === "reset"
          ? "Your password was changed. Log in with the new password."
          : null;
  if (!text) return null;
  return <p className="mb-4 rounded-xl bg-brand-soft px-3.5 py-2.5 text-sm text-brand-dark">{text}</p>;
}

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const router = useRouter();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/api/auth/login", json("POST", { email, password }), false);
      router.push("/chat");
    } catch (err) {
      setError((err as ApiError).message);
      setBusy(false);
    }
  }

  return (
    <AuthCard title="Log in">
      <Suspense fallback={null}>
        <ReasonNote />
      </Suspense>
      <form onSubmit={submit} className="flex flex-col gap-3">
        <label className="text-sm font-medium">
          Email
          <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} className={`${input} mt-1`} />
        </label>
        <label className="text-sm font-medium">
          Password
          <input
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={`${input} mt-1`}
          />
        </label>
        <ErrorNote message={error} />
        <button type="submit" className={`${btn.primary} mt-1`} disabled={busy}>
          {busy ? "Logging in..." : "Log in"}
        </button>
        <Link href="/forgot-password" className="text-center text-sm text-brand hover:underline">
          Forgot password?
        </Link>
      </form>
    </AuthCard>
  );
}
