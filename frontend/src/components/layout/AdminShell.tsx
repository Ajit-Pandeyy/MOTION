import { useRef, useState, type ReactNode, type RefObject } from "react";
import {
  ArrowLeft,
  CheckSquare,
  Database,
  FileCheck2,
  History,
  LayoutDashboard,
  Megaphone,
  Menu,
  Users,
  X,
} from "lucide-react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { MotionLogo } from "../brand/MotionLogo";
import { ThemeToggle } from "../ui/ThemeToggle";
import { AnimatedNavIndicator } from "./AnimatedNavIndicator";

function getAdminInitials(name?: string | null): string {
  const parts = (name || "").trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return "AD";
}

interface AdminShellProps {
  title: string;
  children: ReactNode;
}

export function AdminShell({ title, children }: AdminShellProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const desktopNavRef = useRef<HTMLElement>(null);
  const mobileNavRef = useRef<HTMLElement>(null);

  const isAdmin = user?.role === "admin";

  const navItems = [
    { to: "/admin", label: "Overview", icon: LayoutDashboard, end: true, adminOnly: false },
    { to: "/admin/approvals", label: "Approval Queue", icon: CheckSquare, end: false, adminOnly: true },
    { to: "/admin/students", label: "Students", icon: Users, end: false, adminOnly: true },
    { to: "/admin/moderation", label: "Moderation Queue", icon: FileCheck2, end: false, adminOnly: false },
    { to: "/admin/announcements", label: "Announcements", icon: Megaphone, end: false, adminOnly: false },
    { to: "/admin/sources", label: "Sources", icon: Database, end: false, adminOnly: true },
    { to: "/admin/audit-logs", label: "Audit Logs", icon: History, end: false, adminOnly: true },
  ].filter((item) => !item.adminOnly || isAdmin);

  const sidebarContent = (navRef: RefObject<HTMLElement | null>) => (
    <div className="flex h-full flex-col justify-between p-4">
      <div>
        <div className="flex items-center justify-between px-2 pb-5">
          <Link to="/admin" className="flex items-center gap-2" aria-label="MOTION Admin">
            <MotionLogo />
            <span className="rounded border border-[var(--color-border-subtle)] px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider text-[var(--color-text-secondary)]">
              {isAdmin ? "Admin" : "Mod"}
            </span>
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded p-1 text-[var(--color-text-secondary)] lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav ref={navRef} className="relative space-y-1" aria-label="Administrative navigation">
          <AnimatedNavIndicator navRef={navRef} layoutKey={mobileOpen} />
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `relative z-10 flex items-center gap-2.5 rounded-[var(--radius-md)] px-3 py-2 text-xs font-medium transition-colors ${
                    isActive
                      ? "text-[var(--color-text-primary)]"
                      : "text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="space-y-2 border-t border-[var(--color-border-subtle)] pt-4">
        <Link
          to="/dashboard"
          className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-2 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-subtle)]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Student View</span>
        </Link>
        <button
          type="button"
          onClick={async () => {
            await logout();
            navigate("/login", { replace: true });
          }}
          className="w-full rounded-[var(--radius-md)] px-3 py-2 text-left text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
        >
          Sign out ({user?.email})
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[var(--color-bg-canvas)] text-[var(--color-text-primary)]">
      <aside className="hidden w-60 shrink-0 border-r border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] lg:block">
        {sidebarContent(desktopNavRef)}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="fixed inset-0 bg-black/40" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-50 w-64 border-r border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)]">
            {sidebarContent(mobileNavRef)}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center justify-between border-b border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open admin menu"
              className="rounded p-1.5 text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <span className="text-xs text-[var(--color-text-muted)]">Admin Console /</span>
            <h1 className="font-display text-sm font-semibold">{title}</h1>
          </div>

          <div className="flex items-center gap-2.5">
            <ThemeToggle />
            <span
              title={user?.display_name || user?.email || "Administrator"}
              aria-label={`Signed in as ${user?.display_name || user?.email || "Administrator"}`}
              className="tactile-selected flex h-7 w-7 items-center justify-center rounded-full text-xs font-semibold text-[var(--color-text-primary)]"
            >
              {getAdminInitials(user?.display_name || user?.email)}
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
