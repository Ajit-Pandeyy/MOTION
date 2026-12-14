import { useState, type FormEvent } from "react";
import { Moon, Sun } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { registerStudent } from "../api/user";
import { MotionLogo } from "../components/brand/MotionLogo";
import { useTheme } from "../context/ThemeContext";

export function RegisterPage() {
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [institutionSlug, setInstitutionSlug] = useState("abes");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail.endsWith("@abes.ac.in")) {
      setError("Please use your institutional @abes.ac.in email address.");
      return;
    }
    if (password.length < 10) {
      setError("Password must be at least 10 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await registerStudent({
        full_name: fullName.trim(),
        email: normalizedEmail,
        institution_slug: institutionSlug,
        password,
      });
      navigate("/login?registered=1");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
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
          Student Registration
        </p>
        <h1 className="mt-2 font-display text-2xl font-bold tracking-tight">Create your MOTION account</h1>
        <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
          Register with your @abes.ac.in email and a new MOTION-specific password. Do not enter your Outlook password.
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
            <label htmlFor="full-name" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              Full name
            </label>
            <input
              id="full-name"
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Ajit Pandey"
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm outline-none focus:border-[var(--color-text-primary)]"
            />
          </div>

          <div>
            <label htmlFor="reg-email" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              ABES institutional email
            </label>
            <input
              id="reg-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@abes.ac.in"
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm outline-none focus:border-[var(--color-text-primary)]"
            />
          </div>

          <div>
            <label htmlFor="college" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              College
            </label>
            <select
              id="college"
              value={institutionSlug}
              onChange={(e) => setInstitutionSlug(e.target.value)}
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm outline-none focus:border-[var(--color-text-primary)]"
            >
              <option value="abes">ABES Engineering College</option>
            </select>
          </div>

          <div>
            <label htmlFor="reg-password" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              Password (minimum 10 characters)
            </label>
            <input
              id="reg-password"
              type="password"
              required
              minLength={10}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Use a long passphrase"
              className="mt-1.5 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-sm outline-none focus:border-[var(--color-text-primary)]"
            />
          </div>

          <div>
            <label htmlFor="confirm-password" className="block text-xs font-medium text-[var(--color-text-secondary)]">
              Confirm password
            </label>
            <input
              id="confirm-password"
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
            {submitting ? "Creating account..." : "Create account"}
          </button>

          <p className="pt-1 text-center text-xs text-[var(--color-text-secondary)]">
            Already registered?{" "}
            <Link to="/login" className="font-medium text-[var(--color-text-primary)] underline underline-offset-4">
              Sign in
            </Link>
          </p>
        </form>
      </main>
    </div>
  );
}
