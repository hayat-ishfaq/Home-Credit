"use client";

import { useRef, useState, type FormEvent } from "react";
import { ApiError } from "@/lib/api-client";
import { useAuth, useHydrated } from "@/components/auth-provider";

function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const body = error.body;
    if (
      body &&
      typeof body === "object" &&
      "detail" in body &&
      typeof body.detail === "string"
    ) {
      return body.detail;
    }
  }
  return error instanceof Error
    ? error.message
    : "The request could not be completed.";
}

export function AuthControls() {
  const { user, isLoading, sessionError, signIn, signOut, changePassword } =
    useAuth();
  const hasMounted = useHydrated();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const detailsRef = useRef<HTMLDetailsElement>(null);

  async function handleSignIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      await signIn(email, password);
      setPassword("");
      if (detailsRef.current) {
        detailsRef.current.open = false;
      }
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSignOut() {
    setSubmitting(true);
    setError("");
    try {
      await signOut();
      if (detailsRef.current) {
        detailsRef.current.open = false;
      }
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSubmitting(false);
    }
  }

  async function handlePasswordChange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      await changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setPassword("");
      setNotice("Password changed. Sign in again with your new password.");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSubmitting(false);
    }
  }

  const panelError = error || sessionError;

  return (
    <details className="auth-controls" ref={detailsRef}>
      <summary className="auth-summary" suppressHydrationWarning>
        {!hasMounted || isLoading
          ? "Checking session…"
          : user
            ? `${user.email} · ${user.role.replaceAll("_", " ")}`
            : "Sign in"}
      </summary>
      <div className="auth-panel">
        {!hasMounted || isLoading ? (
          <p role="status">Restoring your session…</p>
        ) : user?.must_change_password ? (
          <form className="auth-form" onSubmit={handlePasswordChange}>
            <p className="auth-panel-title">Change your initial password</p>
            <label>
              Current password
              <input
                autoComplete="current-password"
                onChange={(event) => setCurrentPassword(event.currentTarget.value)}
                required
                type="password"
                value={currentPassword}
              />
            </label>
            <label>
              New password
              <input
                autoComplete="new-password"
                minLength={10}
                onChange={(event) => setNewPassword(event.currentTarget.value)}
                required
                type="password"
                value={newPassword}
              />
            </label>
            <button
              className="button button-primary"
              disabled={submitting}
              type="submit"
            >
              {submitting ? "Updating…" : "Change password"}
            </button>
          </form>
        ) : user ? (
          <div className="auth-form">
            <p className="auth-panel-title">Signed in as {user.email}</p>
            <p className="auth-role">Role: {user.role.replaceAll("_", " ")}</p>
            <button
              className="button button-secondary"
              disabled={submitting}
              onClick={handleSignOut}
              type="button"
            >
              {submitting ? "Signing out…" : "Sign out"}
            </button>
          </div>
        ) : (
          <form className="auth-form" onSubmit={handleSignIn}>
            <p className="auth-panel-title">Sign in to CreditLens</p>
            <label>
              Email
              <input
                autoComplete="username"
                onChange={(event) => setEmail(event.currentTarget.value)}
                required
                type="email"
                value={email}
              />
            </label>
            <label>
              Password
              <input
                autoComplete="current-password"
                onChange={(event) => setPassword(event.currentTarget.value)}
                required
                type="password"
                value={password}
              />
            </label>
            <button
              className="button button-primary"
              disabled={submitting}
              type="submit"
            >
              {submitting ? "Signing in…" : "Sign in"}
            </button>
          </form>
        )}
        {panelError && <p className="auth-message auth-error" role="alert">{panelError}</p>}
        {notice && <p className="auth-message" role="status">{notice}</p>}
      </div>
    </details>
  );
}
