// Fetch wrapper for the backend. The login session is an httpOnly cookie, so no token lives in JavaScript.

import { errorText } from "./text";

export type Role = "sales_person" | "sales_manager" | "admin";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
}

export interface Source {
  n: number;
  document_id: number;
  title: string;
  url: string | null;
  source_type: "upload" | "web";
  updated_at: string;
}

export interface ChatSummary {
  id: number;
  title: string;
  customer_id: number | null;
  customer_name: string | null;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: number;
  sender: "user" | "agent";
  text: string;
  sources: Source[];
  feedback: "up" | "down" | null;
  created_at: string;
}

export interface ChatDetail extends ChatSummary {
  messages: Message[];
}

export interface Customer {
  id: number;
  name: string;
  notes: string;
  updated_at: string;
  chat_count: number;
}

export interface CustomerDetail extends Customer {
  chats: ChatSummary[];
}

export interface DocumentRow {
  id: number;
  title: string;
  source_type: "upload" | "web";
  source_url: string | null;
  file_type: string;
  word_count: number;
  chunk_count: number;
  updated_at: string;
}

export interface ScrapeRun {
  id: number;
  status: "running" | "done" | "failed";
  started_at: string;
  finished_at: string | null;
  pages_added: number;
  pages_changed: number;
  pages_removed: number;
  pages_failed: number;
  report: {
    added?: string[];
    changed?: string[];
    removed?: string[];
    failed?: { url: string; error: string }[];
    short_pages?: { url: string; words: number }[];
    skipped_by_robots?: string[];
    unchanged?: number;
    pages_fetched?: number;
    stopped_at_limit?: boolean;
    error?: string;
  };
}

export interface Downvoted {
  message_id: number;
  question: string;
  answer: string;
  sources: Source[];
  created_at: string;
}

export interface ReportSummary {
  weeks: string[];
  chats_per_user: { user: string; counts: number[] }[];
  cost_per_day: { date: string; tokens_in: number; tokens_out: number; cost_usd: number }[];
  cost_today_usd: number;
  daily_limit_usd: number;
  top_products: { title: string; answers: number }[];
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
  ) {
    super(errorText(code, status));
  }
}

function goToLogin(code: string) {
  if (typeof window === "undefined" || window.location.pathname.startsWith("/login")) return;
  const reason = code === "session_expired" ? "?reason=idle" : code === "account_disabled" ? "?reason=disabled" : "";
  // A full page load clears every chat and user detail held in memory.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.assign(`/login${reason}`);
}

async function codeOf(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return "invalid_input";
  } catch {
    // not JSON
  }
  return `http_${res.status}`;
}

export async function request(path: string, init: RequestInit = {}, redirectOn401 = true): Promise<Response> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  let res: Response;
  try {
    res = await fetch(path, { ...init, headers, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "network_error");
  }
  if (!res.ok) {
    const code = await codeOf(res);
    if (res.status === 401 && redirectOn401) goToLogin(code);
    throw new ApiError(res.status, code);
  }
  return res;
}

export async function api<T>(path: string, init: RequestInit = {}, redirectOn401 = true): Promise<T> {
  const res = await request(path, init, redirectOn401);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const json = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});
