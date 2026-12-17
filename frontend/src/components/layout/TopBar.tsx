import { Bell, Menu, PanelLeft, PanelRight, Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { ThemeToggle } from "../ui/ThemeToggle";

function getInitials(name?: string | null): string {
  const parts = (name || "").trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
  }
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }
  return "U";
}

function SignOutMenuButton({ onDone }: { onDone: () => void }) {
  const { logout } = useAuth();
  const navigate = useNavigate();
  return (
    <button
      type="button"
      onClick={async () => {
        onDone();
        await logout();
        navigate("/login", { replace: true });
      }}
      className="mt-1 block w-full rounded-md px-2.5 py-1.5 text-left text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
    >
      Sign out
    </button>
  );
}

interface TopBarProps {
  breadcrumbSection: string;
  breadcrumbPage: string;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  onToggleSidebar: () => void;
  onToggleMobileMenu: () => void;
  onToggleRightPanel: () => void;
  rightPanelOpen: boolean;
}

export function TopBar({
  breadcrumbSection,
  breadcrumbPage,
  searchQuery,
  onSearchChange,
  onToggleSidebar,
  onToggleMobileMenu,
  onToggleRightPanel,
  rightPanelOpen,
}: TopBarProps) {
  const { user } = useAuth();
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const displayName = user?.display_name || "Student";
  const initials = getInitials(displayName);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "/") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-4 sm:px-6">
      {/* Left: toggles + breadcrumb */}
      <div className="flex min-w-0 items-center gap-2.5">
        <button
          type="button"
          onClick={onToggleMobileMenu}
          aria-label="Open navigation menu"
          className="tactile-utility rounded-md p-1.5 text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>

        <button
          type="button"
          onClick={onToggleSidebar}
          aria-label="Toggle sidebar"
          className="tactile-utility hidden rounded-md p-1.5 text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] lg:inline-flex"
        >
          <PanelLeft className="h-4 w-4" />
        </button>

        <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-[13px]">
          <span className="hidden text-[var(--color-text-muted)] sm:inline">{breadcrumbSection}</span>
          <span className="hidden text-[var(--color-text-muted)] sm:inline">/</span>
          <span className="truncate font-medium text-[var(--color-text-primary)]">{breadcrumbPage}</span>
        </nav>
      </div>

      {/* Right: search, theme, notifications, right-panel toggle, avatar */}
      <div className="flex items-center gap-1.5 sm:gap-2">
        <div className="relative hidden sm:block">
          <Search
            className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--color-text-muted)]"
            aria-hidden="true"
          />
          <input
            ref={searchInputRef}
            type="search"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search announcements..."
            aria-label="Search announcements"
            className="tactile-recessed h-8 w-44 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] pl-8 pr-9 text-xs text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:border-[var(--color-border-strong)] focus:outline-none md:w-56"
          />
          <span className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-[10px] text-[var(--color-text-muted)]">
            ⌘/
          </span>
        </div>

        <ThemeToggle />

        {/* Notifications Entry Point */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setNotifOpen((o) => !o);
              setProfileOpen(false);
            }}
            aria-label="Notifications"
            aria-expanded={notifOpen}
            className="relative rounded-md p-1.5 text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
          >
            <Bell className="h-4 w-4" />
            <span className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-[var(--color-accent)]" />
          </button>

          {notifOpen ? (
            <div
              role="region"
              aria-label="Recent notifications"
              className="absolute right-0 mt-2 w-72 rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] p-3 shadow-[var(--shadow-elevated)]"
            >
              <p className="micro-label mb-2">Notifications</p>
              <p className="text-xs leading-relaxed text-[var(--color-text-secondary)]">
                2 deadlines approaching this week (Mock preview). Live alerts will connect in a
                later milestone.
              </p>
            </div>
          ) : null}
        </div>

        {/* Right Panel Toggle */}
        <button
          type="button"
          onClick={onToggleRightPanel}
          aria-label={rightPanelOpen ? "Hide contextual panel" : "Show contextual panel"}
          title="Toggle contextual panel"
          className="tactile-utility rounded-md p-1.5 text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]"
        >
          <PanelRight className="h-4 w-4" />
        </button>

        {/* Profile / Avatar Menu */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setProfileOpen((o) => !o);
              setNotifOpen(false);
            }}
            aria-label="Open user menu"
            aria-expanded={profileOpen}
            className="tactile-selected motion-press flex h-7 w-7 items-center justify-center rounded-full text-xs font-semibold text-[var(--color-text-primary)]"
          >
            {initials}
          </button>

          {profileOpen ? (
            <div
              role="menu"
              className="motion-popover-enter absolute right-0 mt-2 w-52 rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] p-1.5 shadow-[var(--shadow-elevated)]"
            >
              <div className="border-b border-[var(--color-border-subtle)] px-2.5 py-2">
                <p className="truncate text-xs font-semibold text-[var(--color-text-primary)]">{displayName}</p>
                <p className="truncate text-[11px] text-[var(--color-text-muted)]">
                  {user?.email || "Authenticated Account"}
                </p>
              </div>
              <Link
                to="/profile"
                onClick={() => setProfileOpen(false)}
                className="mt-1 block rounded-md px-2.5 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
              >
                My Profile
              </Link>
              <Link
                to="/settings"
                onClick={() => setProfileOpen(false)}
                className="block rounded-md px-2.5 py-1.5 text-xs text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
              >
                Settings
              </Link>
              <SignOutMenuButton onDone={() => setProfileOpen(false)} />
            </div>
          ) : null}
        </div>
      </div>
    </header>
  );
}
