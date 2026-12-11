"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { AuthControls } from "@/components/auth-controls";
import { useAuth } from "@/components/auth-provider";

const navigation = [
  { label: "Overview", href: "/", icon: "overview" },
  { label: "Score applicant", href: "/score", icon: "score" },
  { label: "Compare modes", href: "/score/compare", icon: "compare" },
  { label: "Batch scoring", href: "/batch", icon: "batch" },
  { label: "Prediction history", href: "/history", icon: "history" },
  { label: "Cost & threshold", href: "/settings/cost", icon: "cost" },
  { label: "Fairness", href: "/fairness", icon: "fairness" },
  { label: "Model information", href: "/models", icon: "models" },
  { label: "Admin", href: "/admin/users", icon: "admin" },
] as const;

function NavIcon({ name }: { name: (typeof navigation)[number]["icon"] }) {
  const common = {
    "aria-hidden": true as const,
    className: "nav-icon",
    fill: "none",
    height: 16,
    stroke: "currentColor",
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    strokeWidth: 1.8,
    viewBox: "0 0 24 24",
    width: 16,
  };

  switch (name) {
    case "overview":
      return (
        <svg {...common}>
          <rect height="7" rx="1.5" width="7" x="3" y="3" />
          <rect height="7" rx="1.5" width="7" x="14" y="3" />
          <rect height="7" rx="1.5" width="7" x="14" y="14" />
          <rect height="7" rx="1.5" width="7" x="3" y="14" />
        </svg>
      );
    case "score":
      return (
        <svg {...common}>
          <path d="M12 20h9" />
          <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />
        </svg>
      );
    case "compare":
      return (
        <svg {...common}>
          <path d="M16 3h5v5" />
          <path d="M8 3H3v5" />
          <path d="M12 22v-8.3a4 4 0 0 0-1.17-2.83L3 3" />
          <path d="m15 9 6-6" />
        </svg>
      );
    case "batch":
      return (
        <svg {...common}>
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
          <polyline points="14 2 14 8 20 8" />
          <line x1="8" x2="16" y1="13" y2="13" />
          <line x1="8" x2="16" y1="17" y2="17" />
        </svg>
      );
    case "history":
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="9" />
          <polyline points="12 7 12 12 15.5 14" />
        </svg>
      );
    case "cost":
      return (
        <svg {...common}>
          <line x1="4" x2="20" y1="7" y2="7" />
          <circle cx="9" cy="7" r="2.5" />
          <line x1="4" x2="20" y1="17" y2="17" />
          <circle cx="15" cy="17" r="2.5" />
        </svg>
      );
    case "fairness":
      return (
        <svg {...common}>
          <line x1="12" x2="12" y1="3" y2="21" />
          <path d="M5 7h14" />
          <path d="m5 7-2 6h4l-2-6Z" />
          <path d="m19 7-2 6h4l-2-6Z" />
          <path d="M8 21h8" />
        </svg>
      );
    case "models":
      return (
        <svg {...common}>
          <ellipse cx="12" cy="5" rx="8" ry="3" />
          <path d="M4 5v14c0 1.66 3.58 3 8 3s8-1.34 8-3V5" />
          <path d="M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3" />
        </svg>
      );
    case "admin":
      return (
        <svg {...common}>
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
        </svg>
      );
  }
}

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
                      <NavIcon name={item.icon} />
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
          <div className="topbar-actions">
            <AuthControls />
            <span className="workspace-tag">
              <span aria-hidden="true" className="workspace-tag-dot" />
              Public dataset
            </span>
          </div>
        </header>

        <main className="main-content" id="main-content">
          {process.env.NEXT_PUBLIC_STATIC_DEMO === "true" && (
            <p className="static-demo-banner" role="status">
              Backend offline on this static demo. Sign-in and scoring require the local or Compose deployment.
            </p>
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
