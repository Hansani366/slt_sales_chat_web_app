"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { btn, Card, ErrorNote, input, Page, PageTitle } from "@/components/ui";
import { api, ApiError, json, type ChatSummary } from "@/lib/api";
import { dateTime } from "@/lib/format";

// FR-020 to FR-023: find, open, rename and delete your own chats.
export default function HistoryPage() {
  const [query, setQuery] = useState("");
  const [chats, setChats] = useState<ChatSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<number | null>(null);
  const [newTitle, setNewTitle] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => {
      api<ChatSummary[]>(`/api/chats?q=${encodeURIComponent(query)}`)
        .then(setChats)
        .catch((e: ApiError) => setError(e.message));
    }, 250);
    return () => window.clearTimeout(timer);
  }, [query]);

  async function rename(id: number) {
    try {
      const chat = await api<ChatSummary>(`/api/chats/${id}`, json("PATCH", { title: newTitle }));
      setChats((list) => list?.map((c) => (c.id === id ? chat : c)) ?? null);
      setEditing(null);
    } catch (e) {
      setError((e as ApiError).message);
    }
  }

  async function remove(chat: ChatSummary) {
    if (!window.confirm(`Delete the chat "${chat.title}"? This cannot be undone.`)) return;
    try {
      await api(`/api/chats/${chat.id}`, { method: "DELETE" });
      setChats((list) => list?.filter((c) => c.id !== chat.id) ?? null);
    } catch (e) {
      setError((e as ApiError).message);
    }
  }

  return (
    <Page>
      <PageTitle title="Chat history" subtitle="Only you can see your chats.">
        <Link href="/chat" className={btn.primary}>
          New chat
        </Link>
      </PageTitle>
      <label htmlFor="search" className="sr-only">
        Search your chats
      </label>
      <input
        id="search"
        type="search"
        placeholder="Search your chats"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        className={`${input} mb-4`}
      />
      <ErrorNote message={error} />
      {chats === null ? (
        <p className="text-sm text-muted">Loading...</p>
      ) : chats.length === 0 ? (
        <Card>
          <p className="text-sm text-muted">{query ? "No chat matches your search." : "You have no chats yet."}</p>
        </Card>
      ) : (
        <ul className="flex flex-col gap-2">
          {chats.map((chat) => (
            <li key={chat.id} className="rounded-2xl border border-line bg-white p-3.5 shadow-sm">
              {editing === chat.id ? (
                <form
                  className="flex flex-wrap gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    rename(chat.id);
                  }}
                >
                  <label htmlFor={`title-${chat.id}`} className="sr-only">
                    New name
                  </label>
                  <input
                    id={`title-${chat.id}`}
                    autoFocus
                    required
                    maxLength={120}
                    value={newTitle}
                    onChange={(e) => setNewTitle(e.target.value)}
                    className={`${input} min-w-0 flex-1`}
                  />
                  <button type="submit" className={btn.primary}>
                    Save
                  </button>
                  <button type="button" className={btn.secondary} onClick={() => setEditing(null)}>
                    Cancel
                  </button>
                </form>
              ) : (
                <div className="flex flex-wrap items-center gap-2">
                  <Link href={`/chat/${chat.id}`} className="min-w-0 flex-1">
                    <div className="truncate text-sm font-semibold text-ink hover:text-brand">{chat.title}</div>
                    <div className="mt-0.5 text-xs text-muted">
                      {dateTime(chat.updated_at)}
                      {chat.customer_name && <span className="ml-2 rounded-full bg-accent-soft px-2 py-0.5 text-accent">{chat.customer_name}</span>}
                    </div>
                  </Link>
                  <div className="flex gap-1.5">
                    <button
                      className={btn.small}
                      onClick={() => {
                        setEditing(chat.id);
                        setNewTitle(chat.title);
                      }}
                    >
                      Rename
                    </button>
                    <button className={`${btn.small} text-danger`} onClick={() => remove(chat)}>
                      Delete
                    </button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </Page>
  );
}
