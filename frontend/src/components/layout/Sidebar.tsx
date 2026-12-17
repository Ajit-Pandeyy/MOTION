import {
  Award,
  Bookmark,
  Briefcase,
  Calendar,
  Compass,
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
import { useRef, type RefObject } from "react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { MotionLogo } from "../brand/MotionLogo";
import { AnimatedNavIndicator } from "./AnimatedNavIndicator";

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
  const desktopNavRef = useRef<HTMLElement>(null);
  const mobileNavRef = useRef<HTMLElement>(null);

  const navLinkClass = (isCompact: boolean, isActive: boolean, extra = "") =>
    `relative z-10 flex items-center ${extra} ${
      isCompact ? "justify-center px-2" : "px-2.5"
    } rounded-[var(--radius-md)] py-1.5 text-[13px] font-medium transition-colors duration-150 ${
      isActive
        ? "text-[var(--color-text-primary)]"
        : "text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
    }`;

  const navContent = (isCompact: boolean, navRef: RefObject<HTMLElement | null>) => (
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
        <nav ref={navRef} aria-label="Primary navigation" className="relative space-y-5">
        <AnimatedNavIndicator navRef={navRef} layoutKey={`${isCompact}-${mobileOpen}`} />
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
                  className={({ isActive }) => navLinkClass(isCompact, isActive, "justify-between")}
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
                  className={({ isActive }) => navLinkClass(isCompact, isActive, "gap-2.5")}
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
                  className={({ isActive }) => navLinkClass(isCompact, isActive, "gap-2.5")}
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
                  className={({ isActive }) => navLinkClass(isCompact, isActive, "gap-2.5")}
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
        <div className="mx-3 border-t border-[var(--color-border-subtle)] px-2 pt-3">
          <p className="text-[11px] font-medium text-[var(--color-text-secondary)]">
            ABES Engineering College
          </p>
          <p className="mt-0.5 text-[10px] text-[var(--color-text-muted)]">
            Verified Institutional Feed
          </p>
        </div>
      ) : null}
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
        {navContent(collapsed, desktopNavRef)}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-40 flex lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div
            className="fixed inset-0 bg-black/35"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 overflow-y-auto border-r border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)]">
            {navContent(false, mobileNavRef)}
          </aside>
        </div>
      ) : null}
    </>
  );
}
