import { useState } from "react";
import { Moon, RefreshCw, Sun } from "lucide-react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { MotionLogo } from "../components/brand/MotionLogo";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

export function PendingApprovalPage() {
  const navigate = useNavigate();
  const { user, userLoading, refreshAuth, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [checking, setChecking] = useState(false);

  if (!userLoading && !user) {
    return <Navigate to="/login" replace />;
  }

  if (!userLoading && user?.account_status === "approved") {
    return <Navigate to="/dashboard" replace />;
  }

  const handleRecheck = async () => {
    setChecking(true);
    try {
      const updated = await refreshAuth();
      if (updated?.account_status === "approved") {
        navigate("/dashboard", { replace: true });
      }
    } finally {
      setChecking(false);
    }
  };

  const handleSignOut = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="min-h-screen bg-[var(--color-bg-canvas)] text-[var(--color-text-primary)]">
      <header className="border-b border-[var(--color-border-subtle)]">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
          <Link to="/" aria-label="MOTION home">
            <MotionLogo />
          </Link>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            className="rounded-md p-2 text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </header>

      <main className="mx-auto flex max-w-lg flex-col px-4 py-16">
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-8">
          <div className="inline-flex items-center rounded-full border border-[var(--color-border-subtle)] bg-[var(--color-bg-subtle)] px-2.5 py-1 text-[11px] font-medium uppercase tracking-wider text-[var(--color-text-secondary)]">
            Status: {user?.account_status ?? "pending_approval"}
          </div>

          <h1 className="mt-4 font-display text-2xl font-bold tracking-tight">
            Your account is awaiting approval.
          </h1>
          <p className="mt-3 text-sm leading-relaxed text-[var(--color-text-secondary)]">
            Your registration has been submitted. Once the MOTION administrator reviews and approves your account,
            you'll be able to access your campus dashboard.
          </p>

          {user && (
            <p className="mt-4 text-xs text-[var(--color-text-tertiary)]">
              Signed in as <span className="font-medium text-[var(--color-text-primary)]">{user.email}</span>
            </p>
          )}

          <div className="mt-6 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={handleRecheck}
              disabled={checking}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-4 py-2 text-xs font-medium text-[var(--color-bg-canvas)] transition-opacity hover:opacity-90 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${checking ? "animate-spin" : ""}`} />
              <span>{checking ? "Checking..." : "Recheck status"}</span>
            </button>
            <button
              type="button"
              onClick={handleSignOut}
              className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-4 py-2 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
            >
              Sign out
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
