import { Link, useLocation, useNavigate } from "react-router";
import { useCallback, useEffect, useRef, useState } from "react";

import { api, ApiError, json, type ChatDetail, type Customer, type Message, type Source } from "@/lib/api";
import { sourceLabel } from "@/lib/format";
import { sendMessage } from "@/lib/sendMessage";
import { errorText, QUICK_QUESTIONS } from "@/lib/text";
import Markdown, { isAllowedLink } from "./Markdown";
import { btn } from "./ui";

type UiMessage = Omit<Message, "id" | "created_at"> & { key: string; id: number | null; streaming?: boolean };

const LONG_ANSWER = 900; // characters. A longer answer starts folded with "Show more".
let keySeq = 0;
const nextKey = () => `m${++keySeq}`;

function toUi(m: Message): UiMessage {
  return { ...m, key: nextKey() };
}

export default function ChatView() {
  // The URL changes to /chat/<id> after the first question of a new chat. Both URLs use one route
  // (App.tsx). So this view stays mounted and the answer keeps streaming.
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const match = /^\/chat\/(\d+)/.exec(pathname);
  const urlId = match ? Number(match[1]) : null;

  const [chatId, setChatId] = useState<number | null>(null);
  const [title, setTitle] = useState("New chat");
  const [customerId, setCustomerId] = useState<number | null>(null);
  const [customers, setCustomers] = useState<Customer[] | null>(null);
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [retryText, setRetryText] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Follow the URL. /chat starts a new chat and /chat/<id> opens a saved one.
  // While an answer streams the URL is not followed: a new chat changes its URL then.
  const [syncedUrl, setSyncedUrl] = useState<number | null | undefined>(undefined);
  if (!busy && urlId !== syncedUrl) {
    setSyncedUrl(urlId);
    if (urlId !== chatId) {
      setError(null);
      setRetryText(null);
      setMessages([]);
      if (urlId === null) {
        setChatId(null);
        setTitle("New chat");
        setCustomerId(null);
      } else {
        setLoading(true);
      }
    }
  }

  useEffect(() => {
    if (!loading || urlId === null) return;
    let cancelled = false;
    api<ChatDetail>(`/api/chats/${urlId}`)
      .then((chat) => {
        if (cancelled) return;
        setChatId(chat.id);
        setTitle(chat.title);
        setCustomerId(chat.customer_id);
        setMessages(chat.messages.map(toUi));
      })
      .catch((e: ApiError) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [loading, urlId]);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight });
  }, [messages]);

  const loadCustomers = useCallback(() => {
    if (customers === null) api<Customer[]>("/api/customers").then(setCustomers).catch(() => setCustomers([]));
  }, [customers]);

  const patchAgent = (key: string, change: (m: UiMessage) => Partial<UiMessage>) =>
    setMessages((list) => list.map((m) => (m.key === key ? { ...m, ...change(m) } : m)));

  async function send(question: string, retry = false) {
    question = question.trim();
    if (!question || busy) return;
    setBusy(true);
    setError(null);
    setRetryText(null);
    const userKey = nextKey();
    const agentKey = nextKey();
    try {
      let id = chatId;
      if (id === null) {
        const chat = await api<ChatDetail>("/api/chats", json("POST", {}));
        id = chat.id;
        setChatId(id);
        navigate(`/chat/${id}`, { replace: true });
      }
      setMessages((list) => [
        ...list,
        ...(retry ? [] : [{ key: userKey, id: null, sender: "user" as const, text: question, sources: [], feedback: null }]),
        { key: agentKey, id: null, sender: "agent" as const, text: "", sources: [], feedback: null, streaming: true },
      ]);
      if (!retry) setText("");
      if (title === "New chat") setTitle(question.length > 60 ? `${question.slice(0, 57)}...` : question);

      let failed = false;
      await sendMessage(id, question, retry, {
        onText: (piece) => patchAgent(agentKey, (m) => ({ text: m.text + piece })),
        onSources: (sources: Source[]) => patchAgent(agentKey, () => ({ sources })),
        onDone: (messageId) => patchAgent(agentKey, () => ({ id: messageId, streaming: false })),
        onError: (code) => {
          failed = true;
          setError(errorText(code));
          setRetryText(question);
        },
      });
      if (failed) setMessages((list) => list.filter((m) => m.key !== agentKey));
    } catch (e) {
      // The question was not saved (for example the rate limit). Keep it in the input box.
      setMessages((list) => list.filter((m) => m.key !== agentKey && m.key !== userKey));
      if (!retry) setText(question);
      setError(e instanceof ApiError ? e.message : errorText("answer_failed"));
      if (e instanceof ApiError && e.code === "answer_failed") setRetryText(question);
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  }

  async function linkCustomer(value: string) {
    if (chatId === null) return;
    const body = value === "" ? { unlink_customer: true } : { customer_id: Number(value) };
    try {
      const chat = await api<ChatDetail>(`/api/chats/${chatId}`, json("PATCH", body));
      setCustomerId(chat.customer_id);
    } catch (e) {
      setError((e as ApiError).message);
    }
  }

  async function feedback(m: UiMessage, value: "up" | "down") {
    if (m.id === null) return;
    const next = m.feedback === value ? null : value;
    patchAgent(m.key, () => ({ feedback: next }));
    try {
      await api(`/api/messages/${m.id}/feedback`, json("POST", { feedback: next }));
    } catch {
      patchAgent(m.key, () => ({ feedback: m.feedback }));
    }
  }

  const empty = messages.length === 0 && !loading;

  return (
    <div className="flex h-full flex-col">
      {/* Chat header: title and customer link (FR-024) */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-white px-4 py-2.5">
        <h1 className="min-w-0 flex-1 truncate text-sm font-semibold">{title}</h1>
        {chatId !== null && (
          <Link to="/chat" className={btn.small}>
            + New chat
          </Link>
        )}
        {chatId !== null && (
          <label className="flex items-center gap-2 text-xs text-muted">
            <span className="hidden sm:inline">Customer</span>
            <select
              value={customerId ?? ""}
              onFocus={loadCustomers}
              onPointerDown={loadCustomers}
              onChange={(e) => linkCustomer(e.target.value)}
              className="max-w-44 rounded-lg border border-line bg-white px-2 py-1.5 text-xs text-ink"
              aria-label="Link this chat to a customer"
            >
              <option value="">No customer</option>
              {(customers ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
              {customers === null && customerId !== null && <option value={customerId}>Linked customer</option>}
            </select>
          </label>
        )}
      </div>

      {/* Messages */}
      <div ref={listRef} className="min-h-0 flex-1 overflow-y-auto px-3 py-4 sm:px-6" aria-live="polite">
        <div className="mx-auto flex max-w-3xl flex-col gap-4">
          {loading && <p className="text-center text-sm text-muted">Loading the chat...</p>}
          {empty && <EmptyState onPick={(q) => send(q)} disabled={busy} />}
          {messages.map((m) =>
            m.sender === "user" ? (
              <div key={m.key} className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-brand px-4 py-2.5 text-sm text-white">
                <p className="whitespace-pre-wrap break-words">{m.text}</p>
              </div>
            ) : (
              <AgentBubble key={m.key} m={m} onFeedback={feedback} />
            ),
          )}
        </div>
      </div>

      {/* Input at the bottom where the thumb can reach it */}
      <div className="border-t border-line bg-white px-3 pb-3 pt-2 sm:px-6">
        <div className="mx-auto max-w-3xl">
          {error && (
            <div role="alert" className="mb-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-danger">
              <span>{error}</span>
              {retryText && (
                <button className={btn.small} onClick={() => send(retryText, true)} disabled={busy}>
                  Try again
                </button>
              )}
            </div>
          )}
          {/* FR-012 and ISD-008 */}
          <p className="mb-2 flex items-start gap-1.5 rounded-lg bg-warn-soft px-3 py-1.5 text-xs text-warn">
            <span aria-hidden>⚠️</span>
            Do not enter customer ID numbers or bank details.
          </p>
          <form
            className="flex items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              send(text);
            }}
          >
            <label htmlFor="question" className="sr-only">
              Your question
            </label>
            <textarea
              id="question"
              ref={inputRef}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  send(text);
                }
              }}
              rows={1}
              maxLength={2000}
              placeholder="Ask about a product..."
              className="max-h-40 min-h-11 flex-1 resize-none rounded-xl border border-line px-3.5 py-2.5 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
            />
            <button type="submit" className={`${btn.primary} h-11`} disabled={busy || !text.trim()}>
              {busy ? "..." : "Send"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

function EmptyState({ onPick, disabled }: { onPick: (q: string) => void; disabled: boolean }) {
  return (
    <div className="mx-auto mt-6 max-w-md text-center">
      <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-soft text-2xl" aria-hidden>
        💬
      </div>
      <h2 className="text-lg font-semibold">How can I help with your customer?</h2>
      <p className="mt-1 text-sm text-muted">
        Ask about SLT business products. I answer from approved SLT product pages and price lists and show the source.
        I can compare packages and draft a short proposal or a follow-up email.
      </p>
      <div className="mt-5 flex flex-wrap justify-center gap-2">
        {QUICK_QUESTIONS.map((q) => (
          <button
            key={q.label}
            onClick={() => onPick(q.text)}
            disabled={disabled}
            className="rounded-full border border-brand/30 bg-white px-3.5 py-2 text-sm font-medium text-brand hover:bg-brand-soft"
          >
            {q.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function AgentBubble({ m, onFeedback }: { m: UiMessage; onFeedback: (m: UiMessage, v: "up" | "down") => void }) {
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const long = !m.streaming && m.text.length > LONG_ANSWER;

  async function copy() {
    await navigator.clipboard.writeText(m.text);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className="mr-auto w-full max-w-[92%] rounded-2xl rounded-bl-md border border-line bg-white px-4 py-3 text-sm shadow-sm">
      {m.streaming && !m.text ? (
        <div className="flex gap-1.5 py-1.5" role="status" aria-label="The agent is writing">
          <span className="dot" />
          <span className="dot" />
          <span className="dot" />
        </div>
      ) : (
        <div className={long && !expanded ? "relative max-h-72 overflow-hidden" : ""}>
          <Markdown text={m.text} />
          {long && !expanded && <div className="absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-white" />}
        </div>
      )}
      {long && (
        <button onClick={() => setExpanded((v) => !v)} className="mt-1 text-xs font-semibold text-brand">
          {expanded ? "Show less" : "Show more"}
        </button>
      )}

      {/* FR-009 and FR-033: every answer shows its source with the "last updated" date */}
      {m.sources.length > 0 && (
        <div className="mt-3 border-t border-line pt-2">
          <div className="mb-1 text-xs font-semibold text-muted">Sources</div>
          <ul className="flex flex-col gap-1">
            {m.sources.map((s) => (
              <li key={s.n} className="flex gap-1.5 text-xs">
                <span className="text-muted">[{s.n}]</span>
                {s.url && isAllowedLink(s.url) ? (
                  <a href={s.url} target="_blank" rel="noopener noreferrer nofollow" className="text-brand underline break-all">
                    {sourceLabel(s.title, s.updated_at)}
                  </a>
                ) : (
                  <span className="break-all">📄 {sourceLabel(s.title, s.updated_at)}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {!m.streaming && m.id !== null && (
        <div className="mt-2 flex gap-1.5">
          <button
            className={`${btn.small} ${m.feedback === "up" ? "border-accent bg-accent-soft" : ""}`}
            onClick={() => onFeedback(m, "up")}
            aria-pressed={m.feedback === "up"}
            aria-label="Good answer"
          >
            👍
          </button>
          <button
            className={`${btn.small} ${m.feedback === "down" ? "border-red-300 bg-red-50" : ""}`}
            onClick={() => onFeedback(m, "down")}
            aria-pressed={m.feedback === "down"}
            aria-label="Bad answer"
          >
            👎
          </button>
          <button className={btn.small} onClick={copy} aria-label="Copy the answer">
            {copied ? "Copied" : "Copy"}
          </button>
        </div>
      )}
    </div>
  );
}
