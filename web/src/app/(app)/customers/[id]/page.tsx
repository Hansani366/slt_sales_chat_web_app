"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { btn, Card, ErrorNote, input, Page, PageTitle } from "@/components/ui";
import { api, ApiError, json, type ChatSummary, type CustomerDetail } from "@/lib/api";
import { dateTime } from "@/lib/format";

export default function CustomerPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [customer, setCustomer] = useState<CustomerDetail | null>(null);
  const [name, setName] = useState("");
  const [notes, setNotes] = useState("");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<CustomerDetail>(`/api/customers/${id}`)
      .then((c) => {
        setCustomer(c);
        setName(c.name);
        setNotes(c.notes);
      })
      .catch((e: ApiError) => setError(e.message));
  }, [id]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api(`/api/customers/${id}`, json("PATCH", { name, notes }));
      setSaved(true);
      window.setTimeout(() => setSaved(false), 2000);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  async function remove() {
    if (!window.confirm("Delete this customer? The linked chats stay in your history.")) return;
    try {
      await api(`/api/customers/${id}`, { method: "DELETE" });
      router.push("/customers");
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  async function newChat() {
    try {
      const chat = await api<ChatSummary>("/api/chats", json("POST", { customer_id: Number(id) }));
      router.push(`/chat/${chat.id}`);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  if (!customer) {
    return (
      <Page>
        {error ? <ErrorNote message={error} /> : <p className="text-sm text-muted">Loading...</p>}
      </Page>
    );
  }

  return (
    <Page>
      <Link href="/customers" className="mb-3 inline-block text-sm text-brand hover:underline">
        ← All customers
      </Link>
      <PageTitle title={customer.name}>
        <button className={btn.primary} onClick={newChat}>
          New chat for this customer
        </button>
      </PageTitle>

      <Card className="mb-4">
        <form onSubmit={save} className="flex flex-col gap-3">
          <label className="text-sm font-medium">
            Name
            <input required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} className={`${input} mt-1`} />
          </label>
          <label className="text-sm font-medium">
            Notes
            <textarea
              rows={6}
              maxLength={10000}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className={`${input} mt-1`}
              placeholder="Needs and contact times and packages discussed..."
            />
          </label>
          <p className="text-xs text-warn">Do not save customer ID numbers or bank details.</p>
          <ErrorNote message={error} />
          <div className="flex flex-wrap items-center gap-2">
            <button type="submit" className={btn.primary}>
              Save
            </button>
            {saved && <span className="text-sm text-accent">Saved</span>}
            <button type="button" className={`${btn.danger} ml-auto`} onClick={remove}>
              Delete customer
            </button>
          </div>
        </form>
      </Card>

      <h2 className="mb-2 text-sm font-semibold">Linked chats</h2>
      {customer.chats.length === 0 ? (
        <p className="text-sm text-muted">No chat is linked yet. Use the customer box at the top of a chat.</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {customer.chats.map((chat) => (
            <li key={chat.id}>
              <Link href={`/chat/${chat.id}`} className="block rounded-2xl border border-line bg-white p-3.5 shadow-sm hover:border-brand">
                <div className="truncate text-sm font-semibold">{chat.title}</div>
                <div className="text-xs text-muted">{dateTime(chat.updated_at)}</div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Page>
  );
}
