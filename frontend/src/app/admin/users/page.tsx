"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AdminPagination } from "@/components/admin-pagination";
import { useAuth } from "@/components/auth-provider";
import {
  adminErrorMessage,
  adminRequest,
  formatAdminDate,
} from "@/lib/admin-api";
import type {
  AdminPage,
  AdminUser,
  AdminUserRole,
} from "@/lib/admin-types";

const pageSize = 20;

export default function AdminUsersPage() {
  const { accessToken, user, refreshSession } = useAuth();
  const [users, setUsers] = useState<AdminPage<AdminUser> | null>(null);
  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [activeFilter, setActiveFilter] = useState("");
  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0);
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);
  const [updatingUserId, setUpdatingUserId] = useState("");
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<AdminUserRole>("analyst");
  const [initialPassword, setInitialPassword] = useState("");

  const canManage = user?.role === "admin" && !user.must_change_password;
  const request = useCallback(
    <T,>(path: string, options: RequestInit = {}) =>
      adminRequest<T>(path, accessToken ?? "", refreshSession, options),
    [accessToken, refreshSession],
  );

  useEffect(() => {
    if (!accessToken || !canManage) {
      return;
    }
    const controller = new AbortController();
    let active = true;

    async function loadUsers() {
      setLoading(true);
      setError("");
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (query) params.set("query", query);
      if (roleFilter) params.set("role", roleFilter);
      if (activeFilter) params.set("is_active", activeFilter);

      try {
        const result = await request<AdminPage<AdminUser>>(
          `/admin/users?${params.toString()}`,
          { signal: controller.signal },
        );
        if (active) setUsers(result);
      } catch (requestError) {
        if (active && !controller.signal.aborted) {
          setError(adminErrorMessage(requestError, "Users could not be loaded."));
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadUsers();
    return () => {
      active = false;
      controller.abort();
    };
  }, [
    accessToken,
    activeFilter,
    canManage,
    page,
    query,
    reload,
    request,
    roleFilter,
  ]);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreating(true);
    setError("");
    setActionError("");
    setNotice("");
    try {
      await request<AdminUser>("/admin/users", {
        method: "POST",
        body: JSON.stringify({
          email,
          role,
          initial_password: initialPassword,
        }),
      });
      setEmail("");
      setInitialPassword("");
      setNotice(
        "Account created. Share the temporary password securely; the user must change it at first sign-in.",
      );
      setPage(1);
      setReload((value) => value + 1);
    } catch (requestError) {
      setActionError(
        adminErrorMessage(requestError, "The account could not be created."),
      );
    } finally {
      setCreating(false);
    }
  }

  async function updateUser(
    target: AdminUser,
    changes: { role?: AdminUserRole; is_active?: boolean },
  ) {
    setUpdatingUserId(target.id);
    setActionError("");
    setNotice("");
    try {
      await request<AdminUser>(`/admin/users/${target.id}`, {
        method: "PATCH",
        body: JSON.stringify(changes),
      });
      setReload((value) => value + 1);
    } catch (requestError) {
      setActionError(
        adminErrorMessage(requestError, "The account could not be updated."),
      );
    } finally {
      setUpdatingUserId("");
    }
  }

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setQuery(queryInput.trim());
  }

  return (
    <>
      <header className="page-header admin-page-header">
        <p className="eyebrow">ADMINISTRATION</p>
        <h1>Users</h1>
        <p>Create accounts, adjust roles, and suspend access. Passwords are never shown after submission.</p>
      </header>

      <section aria-labelledby="create-user-heading" className="admin-card">
        <div className="section-heading">
          <div>
            <p className="eyebrow">ACCOUNT PROVISIONING</p>
            <h2 id="create-user-heading">Create user</h2>
          </div>
        </div>
        <form className="admin-create-form" onSubmit={handleCreate}>
          <label className="form-field">
            <span>Email</span>
            <input
              autoComplete="off"
              onChange={(event) => setEmail(event.currentTarget.value)}
              required
              type="email"
              value={email}
            />
          </label>
          <label className="form-field">
            <span>Role</span>
            <select
              onChange={(event) => setRole(event.currentTarget.value as AdminUserRole)}
              value={role}
            >
              <option value="analyst">Analyst</option>
              <option value="risk_manager">Risk Manager</option>
              <option value="admin">Admin</option>
            </select>
          </label>
          <label className="form-field">
            <span>Temporary password</span>
            <input
              autoComplete="new-password"
              minLength={10}
              onChange={(event) => setInitialPassword(event.currentTarget.value)}
              required
              type="password"
              value={initialPassword}
            />
          </label>
          <button
            className="button button-primary admin-create-action"
            disabled={creating}
            type="submit"
          >
            {creating ? "Creating…" : "Create account"}
          </button>
        </form>
        <p className="form-footnote">
          The password must pass the server strength check. It is not stored in audit details.
        </p>
        {notice && <p className="form-notice" role="status">{notice}</p>}
        {actionError && <p className="form-error-summary" role="alert">{actionError}</p>}
      </section>

      <section aria-labelledby="user-list-heading" className="admin-card">
        <div className="section-heading">
          <div>
            <p className="eyebrow">ACCESS MANAGEMENT</p>
            <h2 id="user-list-heading">User accounts</h2>
          </div>
        </div>
        <form className="admin-filter-form" onSubmit={applyFilters}>
          <label className="form-field">
            <span>Search email</span>
            <input
              onChange={(event) => setQueryInput(event.currentTarget.value)}
              type="search"
              value={queryInput}
            />
          </label>
          <label className="form-field">
            <span>Role</span>
            <select
              onChange={(event) => {
                setRoleFilter(event.currentTarget.value);
                setPage(1);
              }}
              value={roleFilter}
            >
              <option value="">All roles</option>
              <option value="admin">Admin</option>
              <option value="risk_manager">Risk Manager</option>
              <option value="analyst">Analyst</option>
            </select>
          </label>
          <label className="form-field">
            <span>Status</span>
            <select
              onChange={(event) => {
                setActiveFilter(event.currentTarget.value);
                setPage(1);
              }}
              value={activeFilter}
            >
              <option value="">All accounts</option>
              <option value="true">Active</option>
              <option value="false">Inactive</option>
            </select>
          </label>
          <button className="button button-secondary admin-filter-action" type="submit">
            Search
          </button>
        </form>
        {error && <p className="form-error-summary" role="alert">{error}</p>}
        {loading && <p role="status">Loading user accounts…</p>}
        {!loading && users?.items.length === 0 && (
          <p className="admin-empty-state">No accounts match these filters.</p>
        )}
        {users && users.items.length > 0 && (
          <>
            <div className="table-scroll">
              <table className="admin-table">
                <caption className="sr-only">User accounts and access controls</caption>
                <thead>
                  <tr>
                    <th scope="col">Account</th>
                    <th scope="col">Role</th>
                    <th scope="col">Status</th>
                    <th scope="col">Created</th>
                    <th scope="col">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {users.items.map((account) => {
                    const isSelf = account.id === user?.id;
                    const isUpdating = updatingUserId === account.id;
                    return (
                      <tr key={account.id}>
                        <td>
                          <strong>{account.email}</strong>
                          <span className="admin-id">{account.id}</span>
                          {account.must_change_password && (
                            <span className="admin-subtext">Password change required</span>
                          )}
                        </td>
                        <td>
                          <label className="sr-only" htmlFor={`role-${account.id}`}>
                            Role for {account.email}
                          </label>
                          <select
                            disabled={isSelf || isUpdating}
                            id={`role-${account.id}`}
                            onChange={(event) =>
                              void updateUser(account, {
                                role: event.currentTarget.value as AdminUserRole,
                              })
                            }
                            value={account.role}
                          >
                            <option value="admin">Admin</option>
                            <option value="risk_manager">Risk Manager</option>
                            <option value="analyst">Analyst</option>
                          </select>
                        </td>
                        <td>
                          <span className={account.is_active ? "admin-status active" : "admin-status inactive"}>
                            {account.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>
                        <td>{formatAdminDate(account.created_at)} UTC</td>
                        <td>
                          {isSelf ? (
                            <span className="admin-subtext">Your account is protected</span>
                          ) : (
                            <button
                              className="button button-secondary admin-row-action"
                              disabled={isUpdating}
                              onClick={() => {
                                const nextActive = !account.is_active;
                                const verb = nextActive ? "reactivate" : "deactivate";
                                if (window.confirm(`Are you sure you want to ${verb} ${account.email}?`)) {
                                  void updateUser(account, { is_active: nextActive });
                                }
                              }}
                              type="button"
                            >
                              {isUpdating
                                ? "Saving…"
                                : account.is_active
                                  ? "Deactivate"
                                  : "Reactivate"}
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <AdminPagination
              onPageChange={setPage}
              page={users.page}
              total={users.total}
              totalPages={users.total_pages}
            />
          </>
        )}
      </section>
    </>
  );
}
