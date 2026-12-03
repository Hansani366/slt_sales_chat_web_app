"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

import { api, type Role, type User } from "@/lib/api";
import { IDLE_MINUTES, ROLE_NAMES } from "@/lib/text";
import Logo from "./Logo";

const UserContext = createContext<User | null>(null);

export function useUser(): User {
  const user = useContext(UserContext);
  if (!user) throw new Error("useUser outside AppShell");
  return user;
}

const RANK: Record<Role, number> = { sales_person: 0, sales_manager: 1, admin: 2 };

// FR-002: the sales person sees Chat and History and Customers. The manager also sees Reports.
// The admin also sees Knowledge base and Users.
const NAV: { href: string; label: string; min: Role; icon: string }[] = [
  { href: "/chat", label: "Chat", min: "sales_person", icon: "💬" },
  { href: "/history", label: "History", min: "sales_person", icon: "🕘" },
  { href: "/customers", label: "Customers", min: "sales_person", icon: "👥" },
  { href: "/reports", label: "Reports", min: "sales_manager", icon: "📊" },
  { href: "/admin/knowledge", label: "Knowledge base", min: "admin", icon: "📚" },
  { href: "/admin/users", label: "Users", min: "admin", icon: "🔑" },
];

export async function logout(reason = "") {
  try {
    await api("/api/auth/logout", { method: "POST" }, false);
  } finally {
    // A full page load clears every chat and user detail held in memory.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign(`/login${reason ? `?reason=${reason}` : ""}`);
  }
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const pathname = usePathname();
  const lastActive = useRef(0);

  useEffect(() => {
    api<User>("/api/auth/me").then(setUser).catch(() => undefined);
  }, []);

  // FR-006: log out after 30 minutes without activity. The server cookie also ends then.
  const touch = useCallback(() => {
    lastActive.current = Date.now();
  }, []);
  useEffect(() => {
    touch();
    const events = ["pointerdown", "keydown", "scroll", "touchstart"];
    events.forEach((e) => window.addEventListener(e, touch, { passive: true }));
    const timer = window.setInterval(() => {
      if (Date.now() - lastActive.current > IDLE_MINUTES * 60_000) logout("idle");
    }, 30_000);
    return () => {
      events.forEach((e) => window.removeEventListener(e, touch));
      window.clearInterval(timer);
    };
  }, [touch]);

  if (!user) {
    return (
      <div className="flex h-dvh items-center justify-center text-muted" role="status">
        Loading...
      </div>
    );
  }

  const items = NAV.filter((item) => RANK[user.role] >= RANK[item.min]);
  const isActive = (href: string) => pathname === href || pathname.startsWith(`${href}/`);

  const navList = (
    <nav aria-label="Main menu" className="flex flex-col gap-1">
      {items.map((item) => (
        <Link
          key={item.href}
          href={item.href}
          onClick={() => setMenuOpen(false)}
          aria-current={isActive(item.href) ? "page" : undefined}
          className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
            isActive(item.href) ? "bg-brand text-white" : "text-ink hover:bg-brand-soft"
          }`}
        >
          <span aria-hidden>{item.icon}</span>
          {item.label}
        </Link>
      ))}
    </nav>
  );

  const userBox = (
    <div className="border-t border-line pt-3 text-sm">
      <div className="truncate font-medium">{user.full_name || user.email}</div>
      <div className="text-xs text-muted">{ROLE_NAMES[user.role]}</div>
      <button onClick={() => logout()} className="mt-2 text-sm font-medium text-brand hover:underline">
        Log out
      </button>
    </div>
  );

  return (
    <UserContext.Provider value={user}>
      <div className="flex h-dvh">
        {/* Laptop: side menu */}
        <aside className="hidden w-60 shrink-0 flex-col gap-6 border-r border-line bg-white p-4 md:flex">
          <Logo />
          <div className="flex-1">{navList}</div>
          {userBox}
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          {/* Phone: top bar with a menu button. The bottom of the screen stays free for the chat input. */}
          <header className="flex items-center justify-between border-b border-line bg-white px-4 py-2.5 md:hidden">
            <Logo compact />
            <button
              onClick={() => setMenuOpen((open) => !open)}
              aria-expanded={menuOpen}
              aria-controls="phone-menu"
              className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium"
            >
              {menuOpen ? "Close" : "Menu"}
            </button>
          </header>
          {menuOpen && (
            <div id="phone-menu" className="border-b border-line bg-white p-4 md:hidden">
              {navList}
              <div className="mt-3">{userBox}</div>
            </div>
          )}
          <main className="min-h-0 flex-1 overflow-y-auto">{children}</main>
        </div>
      </div>
    </UserContext.Provider>
  );
}
