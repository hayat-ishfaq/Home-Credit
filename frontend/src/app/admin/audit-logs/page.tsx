"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AdminPagination } from "@/components/admin-pagination";
import { useAuth } from "@/components/auth-provider";
import {
  adminErrorMessage,
  adminRequest,
  formatAdminDate,
} from "@/lib/admin-api";
import type { AdminAuditLog, AdminPage } from "@/lib/admin-types";

const pageSize = 20;

export default function AdminAuditLogsPage() {
  const { accessToken, user, refreshSession } = useAuth();
  const [logs, setLogs] = useState<AdminPage<AdminAuditLog> | null>(null);
  const [userInput, setUserInput] = useState("");
  const [actionInput, setActionInput] = useState("");
  const [userId, setUserId] = useState("");
  const [action, setAction] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const canView = user?.role === "admin" && !user.must_change_password;
  const request = useCallback(
    <T,>(path: string, options: RequestInit = {}) =>
      adminRequest<T>(path, accessToken ?? "", refreshSession, options),
    [accessToken, refreshSession],
  );

  useEffect(() => {
    if (!accessToken || !canView) return;
    const controller = new AbortController();
    let active = true;

    async function loadAuditLogs() {
      setLoading(true);
      setError("");
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (userId) params.set("user_id", userId);
      if (action) params.set("action", action);
      try {
        const result = await request<AdminPage<AdminAuditLog>>(
          `/admin/audit-logs?${params.toString()}`,
          { signal: controller.signal },
        );
        if (active) setLogs(result);
      } catch (requestError) {
        if (active && !controller.signal.aborted) {
          setError(adminErrorMessage(requestError, "Audit logs could not be loaded."));
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadAuditLogs();
    return () => {
      active = false;
      controller.abort();
    };
  }, [accessToken, action, canView, page, request, userId]);

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setUserId(userInput.trim());
    setAction(actionInput.trim());
  }

  return (
    <>
      <header className="page-header admin-page-header">
        <p className="eyebrow">ADMINISTRATION</p>
        <h1>Audit log</h1>
        <p>Read-only record of access and administrative changes. Audit entries cannot be edited here.</p>
      </header>

      <section aria-labelledby="audit-log-heading" className="admin-card">
        <div className="section-heading">
          <div>
            <p className="eyebrow">SECURITY EVENTS</p>
            <h2 id="audit-log-heading">Recorded activity</h2>
          </div>
        </div>
        <form className="admin-filter-form" onSubmit={applyFilters}>
          <label className="form-field">
            <span>Actor user ID</span>
            <input
              onChange={(event) => setUserInput(event.currentTarget.value)}
              placeholder="Optional UUID filter"
              type="text"
              value={userInput}
            />
          </label>
          <label className="form-field">
            <span>Action</span>
            <input
              onChange={(event) => setActionInput(event.currentTarget.value)}
              placeholder="For example, user.deactivated"
              type="text"
              value={actionInput}
            />
          </label>
          <button className="button button-secondary admin-filter-action" type="submit">
            Filter
          </button>
        </form>
        {error && <p className="form-error-summary" role="alert">{error}</p>}
        {loading && <p role="status">Loading audit events…</p>}
        {!loading && logs?.items.length === 0 && (
          <p className="admin-empty-state">No audit events match these filters.</p>
        )}
        {logs && logs.items.length > 0 && (
          <>
            <div className="table-scroll">
              <table className="admin-table">
                <caption className="sr-only">Audit events with actor, target, source IP, and details</caption>
                <thead>
                  <tr>
                    <th scope="col">Time (UTC)</th>
                    <th scope="col">Actor user ID</th>
                    <th scope="col">Action</th>
                    <th scope="col">Target</th>
                    <th scope="col">Source IP</th>
                    <th scope="col">Details</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.items.map((entry) => (
                    <tr key={entry.id}>
                      <td>{formatAdminDate(entry.created_at)} UTC</td>
                      <td><span className="admin-id">{entry.user_id ?? "Unknown"}</span></td>
                      <td><code>{entry.action}</code></td>
                      <td><span className="admin-id">{entry.target}</span></td>
                      <td>{entry.ip_address ?? "Unknown"}</td>
                      <td>
                        <pre className="admin-details">
                          {entry.details ? JSON.stringify(entry.details, null, 2) : "—"}
                        </pre>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <AdminPagination
              onPageChange={setPage}
              page={logs.page}
              total={logs.total}
              totalPages={logs.total_pages}
            />
          </>
        )}
      </section>
    </>
  );
}
