import { useState, type FormEvent } from "react";
import { Moon, Sun } from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { confirmPasswordReset } from "../api/user";
import { MotionLogo } from "../components/brand/MotionLogo";
import { useTheme } from "../context/ThemeContext";

export function ResetPasswordPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const { theme, toggleTheme } = useTheme();

  const [token, setToken] = useState(params.get("token") ?? "");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (newPassword.length < 10) {
      setError("New password must be at least 10 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await confirmPasswordReset(token.trim(), newPassword);
      navigate("/login?reset=1", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password reset failed.");
    } finally {
      setSubmitting(false);
    }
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

      <main className="mx-auto flex max-w-md flex-col px-4 py-12 sm:py-16">
        <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--color-text-tertiary)]">
          Account Recovery
        </p>
        <h1 className="mt-2 font-display text-2xl font-bold tracking-tight">Set a new MOTION password</h1>
        <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
          Enter the single-use recovery token provided by your MOTION administrator.
        </p>

        <form
          onSubmit={handleSubmit}
          className="mt-8 space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-6"
        >
          {error && (
            <div
              role="alert"
              className="rounded-[var(--radius-md)] border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-600 dark:text-red-400"
            >
              {error}
            </div>
          )}

          <div>
            <label htmlFor="reset-token" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              Single-use recovery token
            </label>
            <input
              id="reset-token"
              type="text"
              required
              minLength={20}
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm outline-none focus:border-[var(--color-text-primary)]"
            />
          </div>

          <div>
            <label htmlFor="new-password" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              New password (minimum 10 characters)
            </label>
            <input
              id="new-password"
              type="password"
              required
              minLength={10}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm outline-none focus:border-[var(--color-text-primary)]"
            />
          </div>

          <div>
            <label htmlFor="confirm-new-password" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              Confirm new password
            </label>
            <input
              id="confirm-new-password"
              type="password"
              required
              minLength={10}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm outline-none focus:border-[var(--color-text-primary)]"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-4 py-2.5 text-xs font-medium text-[var(--color-bg-canvas)] transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            {submitting ? "Updating password..." : "Update password"}
          </button>

          <p className="pt-1 text-center text-xs text-[var(--color-text-secondary)]">
            <Link to="/login" className="font-medium text-[var(--color-text-primary)] underline underline-offset-4">
              Back to Sign in
            </Link>
          </p>
        </form>
      </main>
    </div>
  );
}
