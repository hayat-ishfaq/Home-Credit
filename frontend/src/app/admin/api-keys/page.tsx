"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AdminPagination } from "@/components/admin-pagination";
import { useAuth } from "@/components/auth-provider";
import {
  adminErrorMessage,
  adminRequest,
  formatAdminDate,
} from "@/lib/admin-api";
import type { AdminApiKey, AdminPage } from "@/lib/admin-types";

const pageSize = 20;

export default function AdminApiKeysPage() {
  const { accessToken, user, refreshSession } = useAuth();
  const [keys, setKeys] = useState<AdminPage<AdminApiKey> | null>(null);
  const [ownerInput, setOwnerInput] = useState("");
  const [ownerId, setOwnerId] = useState("");
  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0);
  const [loading, setLoading] = useState(false);
  const [revokingId, setRevokingId] = useState("");
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");

  const canManage = user?.role === "admin" && !user.must_change_password;
  const request = useCallback(
    <T,>(path: string, options: RequestInit = {}) =>
      adminRequest<T>(path, accessToken ?? "", refreshSession, options),
    [accessToken, refreshSession],
  );

  useEffect(() => {
    if (!accessToken || !canManage) return;
    const controller = new AbortController();
    let active = true;

    async function loadKeys() {
      setLoading(true);
      setError("");
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (ownerId) params.set("user_id", ownerId);
      try {
        const result = await request<AdminPage<AdminApiKey>>(
          `/admin/api-keys?${params.toString()}`,
          { signal: controller.signal },
        );
        if (active) setKeys(result);
      } catch (requestError) {
        if (active && !controller.signal.aborted) {
          setError(adminErrorMessage(requestError, "API keys could not be loaded."));
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadKeys();
    return () => {
      active = false;
      controller.abort();
    };
  }, [accessToken, canManage, ownerId, page, reload, request]);

  function applyFilter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setOwnerId(ownerInput.trim());
  }

  async function revokeKey(key: AdminApiKey) {
    setRevokingId(key.id);
    setActionError("");
    setNotice("");
    try {
      await request<void>(`/admin/api-keys/${key.id}`, { method: "DELETE" });
      setNotice(`API key "${key.name}" was revoked.`);
      setReload((value) => value + 1);
    } catch (requestError) {
      setActionError(
        adminErrorMessage(requestError, "The API key could not be revoked."),
      );
    } finally {
      setRevokingId("");
    }
  }

  return (
    <>
      <header className="page-header admin-page-header">
        <p className="eyebrow">ADMINISTRATION</p>
        <h1>API keys</h1>
        <p>Review key ownership and revoke access. Secret key values are never available in this list.</p>
      </header>

      <section aria-labelledby="admin-keys-heading" className="admin-card">
        <div className="section-heading">
          <div>
            <p className="eyebrow">KEY OVERSIGHT</p>
            <h2 id="admin-keys-heading">Issued keys</h2>
          </div>
        </div>
        <form className="admin-filter-form admin-key-filter" onSubmit={applyFilter}>
          <label className="form-field">
            <span>Owner user ID</span>
            <input
              onChange={(event) => setOwnerInput(event.currentTarget.value)}
              placeholder="Optional UUID filter"
              type="text"
              value={ownerInput}
            />
          </label>
          <button className="button button-secondary admin-filter-action" type="submit">
            Filter
          </button>
        </form>
        <p className="form-footnote">
          Administrators can revoke any key but cannot create scoring keys for other users.
        </p>
        {notice && <p className="form-notice" role="status">{notice}</p>}
        {actionError && <p className="form-error-summary" role="alert">{actionError}</p>}
        {error && <p className="form-error-summary" role="alert">{error}</p>}
        {loading && <p role="status">Loading API keys…</p>}
        {!loading && keys?.items.length === 0 && (
          <p className="admin-empty-state">No API keys match this owner.</p>
        )}
        {keys && keys.items.length > 0 && (
          <>
            <div className="table-scroll">
              <table className="admin-table">
                <caption className="sr-only">Issued API keys and revocation controls</caption>
                <thead>
                  <tr>
                    <th scope="col">Key</th>
                    <th scope="col">Owner user ID</th>
                    <th scope="col">Scopes</th>
                    <th scope="col">Created / last used</th>
                    <th scope="col">Status</th>
                    <th scope="col">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {keys.items.map((key) => (
                    <tr key={key.id}>
                      <td>
                        <strong>{key.name}</strong>
                        <span className="admin-id">{key.id}</span>
                      </td>
                      <td><span className="admin-id">{key.user_id}</span></td>
                      <td>{key.scopes.join(", ")}</td>
                      <td>
                        <span>{formatAdminDate(key.created_at)} UTC</span>
                        <span className="admin-subtext">
                          Last used: {formatAdminDate(key.last_used_at)}
                        </span>
                      </td>
                      <td>
                        <span className={key.revoked_at ? "admin-status inactive" : "admin-status active"}>
                          {key.revoked_at ? "Revoked" : "Active"}
                        </span>
                        {key.revoked_at && (
                          <span className="admin-subtext">
                            {formatAdminDate(key.revoked_at)} UTC
                          </span>
                        )}
                      </td>
                      <td>
                        <button
                          className="button button-secondary admin-row-action"
                          disabled={Boolean(key.revoked_at) || revokingId === key.id}
                          onClick={() => {
                            if (window.confirm(`Revoke the API key "${key.name}"?`)) {
                              void revokeKey(key);
                            }
                          }}
                          type="button"
                        >
                          {revokingId === key.id ? "Revoking…" : "Revoke"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <AdminPagination
              onPageChange={setPage}
              page={keys.page}
              total={keys.total}
              totalPages={keys.total_pages}
            />
          </>
        )}
      </section>
    </>
  );
}
