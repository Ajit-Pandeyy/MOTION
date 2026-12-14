import { useState, type FormEvent } from "react";
import { Moon, Sun } from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { loginStudent } from "../api/user";
import { MotionLogo } from "../components/brand/MotionLogo";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

export function LoginPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const { refreshAuth } = useAuth();
  const { theme, toggleTheme } = useTheme();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const registered = params.get("registered") === "1";

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const user = await loginStudent({ email: email.trim().toLowerCase(), password });
      await refreshAuth();
      if (user.account_status === "pending_approval") {
        navigate("/pending-approval", { replace: true });
      } else {
        navigate("/dashboard", { replace: true });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to sign in.");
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
          Sign in
        </p>
        <h1 className="mt-2 font-display text-2xl font-bold tracking-tight">Welcome back to MOTION</h1>
        <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
          Sign in with your registered @abes.ac.in email and MOTION password.
        </p>

        <form
          onSubmit={handleSubmit}
          className="mt-8 space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-6"
        >
          {registered && (
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-subtle)] px-3 py-2 text-xs text-[var(--color-text-secondary)]">
              Registration submitted. Sign in to check your approval status.
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="rounded-[var(--radius-md)] border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-600 dark:text-red-400"
            >
              {error}
            </div>
          )}

          <div>
            <label htmlFor="login-email" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              Institutional email
            </label>
            <input
              id="login-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@abes.ac.in"
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm outline-none focus:border-[var(--color-text-primary)]"
            />
          </div>

          <div>
            <label htmlFor="login-password" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              Password
            </label>
            <input
              id="login-password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm outline-none focus:border-[var(--color-text-primary)]"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-4 py-2.5 text-xs font-medium text-[var(--color-bg-canvas)] transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>

          <p className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-[11px] text-[var(--color-text-tertiary)]">
            Need a password reset during the pilot? Contact your MOTION administrator for an assisted single-use reset,{" "}
            <Link to="/reset-password" className="font-medium text-[var(--color-text-primary)] underline underline-offset-4">
              or enter your recovery token here
            </Link>
            .
          </p>

          <p className="pt-1 text-center text-xs text-[var(--color-text-secondary)]">
            New to MOTION?{" "}
            <Link to="/register" className="font-medium text-[var(--color-text-primary)] underline underline-offset-4">
              Create an account
            </Link>
          </p>
        </form>
      </main>
    </div>
  );
}
