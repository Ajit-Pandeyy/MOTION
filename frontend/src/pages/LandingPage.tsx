import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import { Card } from "../components/ui/Card";

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[var(--color-bg-canvas)] px-4 py-12 sm:px-6">
      <div className="mx-auto max-w-4xl">
        <header className="mb-12 flex items-center justify-between border-b border-[var(--color-border-subtle)] pb-5">
          <div>
            <p
              style={{ fontFamily: "var(--font-wordmark)" }}
              className="text-sm font-bold tracking-[0.1em] text-[var(--color-text-primary)]"
            >
              MOTION
            </p>
            <p className="text-xs text-[var(--color-text-muted)]">Stay in the motion.</p>
          </div>
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-3.5 py-2 text-xs font-medium text-white transition-opacity hover:opacity-90"
          >
            <span>Open Workspace</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </header>

        <main className="space-y-8">
          <Card className="p-8 sm:p-10">
            <p className="micro-label mb-3">Student Information Intelligence</p>
            <h1 className="max-w-2xl text-3xl font-semibold tracking-tight text-[var(--color-text-primary)] sm:text-4xl">
              College announcements, structured and calm.
            </h1>
            <p className="mt-4 max-w-2xl text-base leading-relaxed text-[var(--color-text-secondary)]">
              MOTION collects authorized Outlook announcements, filters noise, deduplicates
              repeated threads, and surfaces verified deadlines without exposing private mail.
            </p>

            <div className="mt-8 grid grid-cols-2 gap-4 border-t border-[var(--color-border-subtle)] pt-6 sm:grid-cols-4">
              <div>
                <p className="micro-label">Access</p>
                <p className="mt-1 text-xs font-medium text-[var(--color-text-primary)]">
                  Delegated Mail.Read
                </p>
              </div>
              <div>
                <p className="micro-label">Privacy</p>
                <p className="mt-1 text-xs font-medium text-[var(--color-text-primary)]">
                  Owner-scoped sources
                </p>
              </div>
              <div>
                <p className="micro-label">Pipeline</p>
                <p className="mt-1 text-xs font-medium text-[var(--color-text-primary)]">
                  Filter before LLM
                </p>
              </div>
              <div>
                <p className="micro-label">Phase</p>
                <p className="mt-1 text-xs font-medium text-[var(--color-text-primary)]">
                  Foundation Ready
                </p>
              </div>
            </div>
          </Card>
        </main>
      </div>
    </div>
  );
}
