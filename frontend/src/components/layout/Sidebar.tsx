import {
  Award,
  Bell,
  Bookmark,
  Briefcase,
  Calendar,
  Compass,
  FileText,
  GraduationCap,
  Heart,
  LayoutGrid,
  Megaphone,
  Settings,
  ShieldCheck,
  Sparkles,
  Trophy,
  User,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { MotionLogo } from "../brand/MotionLogo";

interface SidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  savedCount: number;
}

const WORKSPACE_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: LayoutGrid },
  { to: "/announcements", label: "All Updates", icon: Compass },
  { to: "/saved", label: "Saved", icon: Bookmark },
];

const DISCOVER_ITEMS = [
  { to: "/discover/achievements", label: "Student Achievements", icon: Award },
  { to: "/discover/hackathons", label: "Hackathons & Competitions", icon: Trophy },
  { to: "/discover/internships", label: "Internships & Placements", icon: Briefcase },
  { to: "/discover/opportunities", label: "Career & Opportunities", icon: Sparkles },
  { to: "/discover/workshops", label: "Workshops & Events", icon: Calendar },
  { to: "/discover/academic", label: "Academic", icon: GraduationCap },
  { to: "/discover/notices", label: "Notices & Administration", icon: Megaphone },
];

const PERSONAL_ITEMS = [
  { to: "/interests", label: "My Interests", icon: Heart },
  { to: "/profile", label: "My Profile", icon: User },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar({ collapsed, mobileOpen, onCloseMobile, savedCount }: SidebarProps) {
  const { user } = useAuth();
  const canAccessAdmin = user?.role === "admin" || user?.role === "moderator";

  const navContent = (isCompact: boolean) => (
    <div className="flex h-full flex-col justify-between py-4">
      <div className="space-y-5 px-3">
        {/* Brand Header */}
        <div className={`flex items-center ${isCompact ? "justify-center" : "justify-between px-2"}`}>
          <NavLink
            to="/"
            onClick={onCloseMobile}
            aria-label="MOTION home"
            className="flex items-center text-[var(--color-text-primary)]"
          >
            <MotionLogo
              showTagline
              compact={isCompact}
              markClassName="h-[22px] w-[25px]"
              wordmarkClassName="h-3.5 w-auto"
            />
          </NavLink>
          {mobileOpen ? (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation menu"
              className="rounded-md p-1 text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] lg:hidden"
            >
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>

        {/* Workspace */}
        <nav aria-label="Primary navigation" className="space-y-5">
        <div>
          {!isCompact ? (
            <p className="mb-1.5 px-2.5 text-[11px] font-medium text-[var(--color-text-muted)]">
              Workspace
            </p>
          ) : null}
          <ul className="space-y-0.5">
            {WORKSPACE_ITEMS.map(({ to, label, icon: Icon }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  onClick={onCloseMobile}
                  title={isCompact ? label : undefined}
                  className={({ isActive }) =>
                    `flex items-center ${
                      isCompact ? "justify-center px-2" : "justify-between px-2.5"
                    } rounded-[var(--radius-md)] py-1.5 text-[13px] font-medium transition-colors duration-150 ${
                      isActive
                        ? "bg-[var(--color-bg-active)] text-[var(--color-text-primary)]"
                        : "text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
                    }`
                  }
                >
                  <span className="flex items-center gap-2.5 truncate">
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    {!isCompact ? <span className="truncate">{label}</span> : null}
                  </span>
                  {!isCompact && to === "/saved" && savedCount > 0 ? (
                    <span className="rounded-full bg-[var(--color-bg-subtle)] px-1.5 py-0.5 text-[10px] font-semibold text-[var(--color-text-secondary)] tabular-nums">
                      {savedCount}
                    </span>
                  ) : null}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>

        {/* Discover */}
        <div>
          {!isCompact ? (
            <p className="mb-1.5 px-2.5 text-[11px] font-medium text-[var(--color-text-muted)]">
              Discover
            </p>
          ) : null}
          <ul className="space-y-0.5">
            {DISCOVER_ITEMS.map(({ to, label, icon: Icon }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  onClick={onCloseMobile}
                  title={isCompact ? label : undefined}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 ${
                      isCompact ? "justify-center px-2" : "px-2.5"
                    } rounded-[var(--radius-md)] py-1.5 text-[13px] font-medium transition-colors duration-150 ${
                      isActive
                        ? "bg-[var(--color-bg-active)] text-[var(--color-text-primary)]"
                        : "text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {!isCompact ? <span className="truncate">{label}</span> : null}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>

        {/* Personal */}
        <div>
          {!isCompact ? (
            <p className="mb-1.5 px-2.5 text-[11px] font-medium text-[var(--color-text-muted)]">
              Personal
            </p>
          ) : null}
          <ul className="space-y-0.5">
            {PERSONAL_ITEMS.map(({ to, label, icon: Icon }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  onClick={onCloseMobile}
                  title={isCompact ? label : undefined}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 ${
                      isCompact ? "justify-center px-2" : "px-2.5"
                    } rounded-[var(--radius-md)] py-1.5 text-[13px] font-medium transition-colors duration-150 ${
                      isActive
                        ? "bg-[var(--color-bg-active)] text-[var(--color-text-primary)]"
                        : "text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {!isCompact ? <span className="truncate">{label}</span> : null}
                </NavLink>
              </li>
            ))}
            {canAccessAdmin ? (
              <li>
                <NavLink
                  to="/admin"
                  onClick={onCloseMobile}
                  title={isCompact ? "Admin Console" : undefined}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 ${
                      isCompact ? "justify-center px-2" : "px-2.5"
                    } rounded-[var(--radius-md)] py-1.5 text-[13px] font-medium transition-colors duration-150 ${
                      isActive
                        ? "bg-[var(--color-bg-active)] text-[var(--color-text-primary)]"
                        : "text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
                    }`
                  }
                >
                  <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {!isCompact ? <span className="truncate">Admin Console</span> : null}
                </NavLink>
              </li>
            ) : null}
          </ul>
        </div>
        </nav>
      </div>

      {!isCompact ? (
        <div className="mx-3 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-3 py-2.5">
          <div className="flex items-center gap-2 text-xs font-medium text-[var(--color-text-primary)]">
            <FileText className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
            <span>Preview Mode</span>
          </div>
          <p className="mt-1 text-[11px] leading-snug text-[var(--color-text-secondary)]">
            Displaying mock fixtures. Live Outlook sync begins in Milestone 2.
          </p>
        </div>
      ) : (
        <div className="flex justify-center">
          <Bell className="h-4 w-4 text-[var(--color-text-muted)]" aria-hidden="true" />
        </div>
      )}
    </div>
  );

  return (
    <>
      {/* Desktop Persistent Sidebar */}
      <aside
        className={`hidden shrink-0 border-r border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] transition-[width] duration-150 lg:block ${
          collapsed ? "w-16" : "w-56"
        }`}
      >
        {navContent(collapsed)}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-40 flex lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div
            className="fixed inset-0 bg-black/35"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 border-r border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)]">
            {navContent(false)}
          </aside>
        </div>
      ) : null}
    </>
  );
}
