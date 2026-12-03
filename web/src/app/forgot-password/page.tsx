"use client";

import Link from "next/link";
import { useState } from "react";

import AuthCard from "@/components/AuthCard";
import { btn, ErrorNote, input } from "@/components/ui";
import { api, ApiError, json } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/api/auth/forgot", json("POST", { email }), false);
      setSent(true);
    } catch (err) {
      setError((err as ApiError).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard title="Reset your password">
      {sent ? (
        <p className="text-sm">
          If this email has an account, we sent a reset link to it. The link works for one hour. Check your inbox.
        </p>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-3">
          <p className="text-sm text-muted">Enter your work email. We will send you a link to set a new password.</p>
          <label className="text-sm font-medium">
            Email
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className={`${input} mt-1`} />
          </label>
          <ErrorNote message={error} />
          <button type="submit" className={btn.primary} disabled={busy}>
            Send the reset link
          </button>
        </form>
      )}
      <Link href="/login" className="mt-4 block text-center text-sm text-brand hover:underline">
        Back to log in
      </Link>
    </AuthCard>
  );
}
