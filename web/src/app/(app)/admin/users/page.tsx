"use client";

import { useEffect, useState } from "react";

import { useUser } from "@/components/AppShell";
import { btn, Card, ErrorNote, input, Page, PageTitle } from "@/components/ui";
import { api, ApiError, json, type Role, type User } from "@/lib/api";
import { ROLE_NAMES } from "@/lib/text";

const ROLES: Role[] = ["sales_person", "sales_manager", "admin"];

// FR-003 and FR-004: create and disable accounts. A disabled user is logged out at once.
export default function UsersPage() {
  const me = useUser();
  const [users, setUsers] = useState<User[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ email: "", full_name: "", role: "sales_person" as Role, password: "" });
  const [created, setCreated] = useState<string | null>(null);

  useEffect(() => {
    api<User[]>("/api/admin/users").then(setUsers).catch((e: ApiError) => setError(e.message));
  }, []);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setCreated(null);
    try {
      const user = await api<User>("/api/admin/users", json("POST", form));
      setUsers((list) => [...(list ?? []), user].sort((a, b) => a.email.localeCompare(b.email)));
      setCreated(user.email);
      setForm({ email: "", full_name: "", role: "sales_person", password: "" });
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  async function update(user: User, change: Partial<Pick<User, "role" | "is_active">>) {
    if (change.is_active === false && !window.confirm(`Disable ${user.email}? The user is logged out at once.`)) return;
    setError(null);
    try {
      const updated = await api<User>(`/api/admin/users/${user.id}`, json("PATCH", change));
      setUsers((list) => list?.map((u) => (u.id === user.id ? updated : u)) ?? null);
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  return (
    <Page wide>
      <PageTitle title="Users" subtitle="Only staff with an account can use the app." />

      <Card className="mb-5">
        <h2 className="mb-3 text-sm font-semibold">Create a user</h2>
        <form onSubmit={create} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <label className="text-xs font-medium lg:col-span-1">
            Email
            <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className={`${input} mt-1`} />
          </label>
          <label className="text-xs font-medium">
            Full name
            <input maxLength={120} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className={`${input} mt-1`} />
          </label>
          <label className="text-xs font-medium">
            Role
            <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })} className={`${input} mt-1`}>
              {ROLES.map((r) => (
                <option key={r} value={r}>
                  {ROLE_NAMES[r]}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs font-medium">
            First password
            <input
              type="password"
              required
              minLength={10}
              maxLength={72}
              autoComplete="new-password"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className={`${input} mt-1`}
            />
          </label>
          <div className="flex items-end">
            <button type="submit" className={`${btn.primary} w-full`}>
              Create
            </button>
          </div>
        </form>
        <p className="mt-2 text-xs text-muted">Give the first password to the user in person. The user can set a new one with the forgot password link on the login page.</p>
        {created && <p className="mt-2 text-sm text-accent">Created {created}.</p>}
      </Card>

      <ErrorNote message={error} />

      <Card className="mt-3">
        {users === null ? (
          <p className="text-sm text-muted">Loading...</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-muted">
                <tr>
                  <th className="py-2 pr-3 font-medium">Email</th>
                  <th className="py-2 pr-3 font-medium">Name</th>
                  <th className="py-2 pr-3 font-medium">Role</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 font-medium">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id} className="border-t border-line">
                    <td className="py-2 pr-3">{u.email}</td>
                    <td className="py-2 pr-3">{u.full_name}</td>
                    <td className="py-2 pr-3">
                      <select
                        value={u.role}
                        disabled={u.id === me.id}
                        onChange={(e) => update(u, { role: e.target.value as Role })}
                        aria-label={`Role of ${u.email}`}
                        className="rounded-lg border border-line bg-white px-2 py-1 text-sm"
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r}>
                            {ROLE_NAMES[r]}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="py-2 pr-3">
                      <span className={`rounded-full px-2 py-0.5 text-xs ${u.is_active ? "bg-accent-soft text-accent" : "bg-gray-100 text-muted"}`}>
                        {u.is_active ? "Active" : "Disabled"}
                      </span>
                    </td>
                    <td className="py-2 text-right">
                      {u.id !== me.id &&
                        (u.is_active ? (
                          <button className={`${btn.small} text-danger`} onClick={() => update(u, { is_active: false })}>
                            Disable
                          </button>
                        ) : (
                          <button className={btn.small} onClick={() => update(u, { is_active: true })}>
                            Enable
                          </button>
                        ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </Page>
  );
}
