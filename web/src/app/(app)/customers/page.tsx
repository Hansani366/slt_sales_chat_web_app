"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { btn, Card, ErrorNote, input, Page, PageTitle } from "@/components/ui";
import { api, ApiError, json, type Customer } from "@/lib/api";
import { ddmmyyyy } from "@/lib/format";

// FR-024 and FR-025. Each user sees only their own customers.
export default function CustomersPage() {
  const [customers, setCustomers] = useState<Customer[] | null>(null);
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Customer[]>("/api/customers")
      .then(setCustomers)
      .catch((e: ApiError) => setError(e.message));
  }, []);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    try {
      const customer = await api<Customer>("/api/customers", json("POST", { name }));
      setCustomers((list) => [...(list ?? []), customer].sort((a, b) => a.name.localeCompare(b.name)));
      setName("");
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  return (
    <Page>
      <PageTitle title="Customers" subtitle="Link chats to a customer and keep notes before a meeting." />
      <Card className="mb-4">
        <form onSubmit={add} className="flex flex-wrap gap-2">
          <label htmlFor="customer-name" className="sr-only">
            Customer name
          </label>
          <input
            id="customer-name"
            required
            maxLength={200}
            placeholder="Customer or company name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className={`${input} min-w-0 flex-1`}
          />
          <button type="submit" className={btn.primary}>
            Add customer
          </button>
        </form>
        <p className="mt-2 text-xs text-muted">Do not save customer ID numbers or bank details in notes.</p>
      </Card>
      <ErrorNote message={error} />
      {customers === null ? (
        <p className="text-sm text-muted">Loading...</p>
      ) : customers.length === 0 ? (
        <p className="text-sm text-muted">You have no customers yet.</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {customers.map((c) => (
            <li key={c.id}>
              <Link href={`/customers/${c.id}`} className="block rounded-2xl border border-line bg-white p-3.5 shadow-sm hover:border-brand">
                <div className="text-sm font-semibold">{c.name}</div>
                <div className="mt-0.5 text-xs text-muted">
                  {c.chat_count} {c.chat_count === 1 ? "chat" : "chats"} · updated {ddmmyyyy(c.updated_at)}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Page>
  );
}
