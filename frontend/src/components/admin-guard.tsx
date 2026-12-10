"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useAuth, useHydrated } from "@/components/auth-provider";

const adminSections = [
  { label: "Users", href: "/admin/users" },
  { label: "API keys", href: "/admin/api-keys" },
  { label: "Audit log", href: "/admin/audit-logs" },
];

export function AdminGuard({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  const hasMounted = useHydrated();
  const pathname = usePathname();

  if (!hasMounted || isLoading) {
    return <p className="admin-access-state" role="status">Checking administrator access…</p>;
  }
  if (!user) {
    return (
      <p className="admin-access-state" role="status">
        Sign in with an administrator account to open these pages.
      </p>
    );
  }
  if (user.role !== "admin") {
    return (
      <p className="admin-access-state" role="alert">
        Administrator access is required.
      </p>
    );
  }
  if (user.must_change_password) {
    return (
      <p className="admin-access-state" role="status">
        Change your initial password before using administrator tools.
      </p>
    );
  }

  return (
    <>
      <nav aria-label="Admin sections" className="admin-tabs">
        {adminSections.map((section) => (
          <Link
            aria-current={pathname === section.href ? "page" : undefined}
            className="admin-tab"
            href={section.href}
            key={section.href}
          >
            {section.label}
          </Link>
        ))}
      </nav>
      {children}
    </>
  );
}
