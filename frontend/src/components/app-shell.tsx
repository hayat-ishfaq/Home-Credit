"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { AuthControls } from "@/components/auth-controls";
import { useAuth } from "@/components/auth-provider";

const navigation = [
  { label: "Overview", href: "/" },
  { label: "Score applicant", href: "/score" },
  { label: "Compare modes", href: "/score/compare" },
  { label: "Batch scoring", href: "/batch" },
  { label: "Prediction history", href: "/history" },
  { label: "Cost & threshold", href: "/settings/cost" },
  { label: "Fairness", href: "/fairness" },
  { label: "Model information", href: "/models" },
  { label: "Admin", href: "/admin/users" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const { user } = useAuth();

  return (
    <div className="app-frame">
      <aside className="sidebar" data-open={menuOpen}>
        <Link
          aria-label="CreditLens overview"
          className="brand"
          href="/"
          onClick={() => setMenuOpen(false)}
        >
          <span aria-hidden="true" className="brand-mark">
            CL
          </span>
          <span>
            <span className="brand-name">CreditLens</span>
            <span className="brand-caption">Risk research workspace</span>
          </span>
        </Link>

        <p className="nav-label">WORKSPACE</p>
        <nav aria-label="Main navigation" id="main-navigation">
          <ul className="nav-list">
            {navigation
              .filter(
                (item) =>
                  item.href !== "/admin/users" ||
                  (user?.role === "admin" && !user.must_change_password),
              )
              .map((item) => {
                const isActive =
                  item.href === "/admin/users"
                    ? pathname.startsWith("/admin/")
                    : item.href === "/"
                    ? pathname === "/"
                    : pathname === item.href ||
                      pathname.startsWith(`${item.href}/`);

                return (
                  <li key={item.href}>
                    <Link
                      aria-current={isActive ? "page" : undefined}
                      className="nav-link"
                      href={item.href}
                      onClick={() => setMenuOpen(false)}
                    >
                      <span aria-hidden="true" className="nav-indicator" />
                      {item.label}
                    </Link>
                  </li>
                );
              })}
          </ul>
        </nav>

        <div className="sidebar-note">
          <strong>Research demonstrator</strong>
          Use synthetic data only. Results are not for real lending decisions.
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <button
            aria-controls="main-navigation"
            aria-expanded={menuOpen}
            className="mobile-menu-button"
            onClick={() => setMenuOpen((isOpen) => !isOpen)}
            type="button"
          >
            <span aria-hidden="true">{menuOpen ? "×" : "☰"}</span>
            Menu
          </button>
          <span className="topbar-title">Home Credit default-risk lab</span>
          <AuthControls />
          <span className="workspace-tag">Public dataset</span>
        </header>

        <main className="main-content" id="main-content">
          {process.env.NEXT_PUBLIC_STATIC_DEMO === "true" && (
            <p role="status">Backend offline on this static demo. Sign-in and scoring require the local or Compose deployment.</p>
          )}
          {children}
        </main>

        <footer className="disclaimer">
          Decision support only. Trained on a public dataset. Not for real
          lending decisions. A person should make the final decision.
        </footer>
      </div>
    </div>
  );
}
