import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { StateBlock } from "../components/ui/StateBlock";

interface HealthState {
  status: "loading" | "ready" | "error";
  app?: string;
  environment?: string;
}

export function DashboardPage() {
  const [health, setHealth] = useState<HealthState>({ status: "loading" });

  useEffect(() => {
    let active = true;
    fetch("/api/v1/health")
      .then((res) => {
        if (!res.ok) throw new Error("Health check failed");
        return res.json();
      })
      .then((data) => {
        if (active) {
          setHealth({
            status: "ready",
            app: data.app,
            environment: data.environment,
          });
        }
      })
      .catch(() => {
        if (active) {
          setHealth({ status: "error" });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="micro-label">Overview</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight text-[var(--color-text-primary)]">
            Student Dashboard
          </h1>
        </div>
        {health.status === "ready" ? (
          <Badge tone="success">API Connected ({health.environment})</Badge>
        ) : health.status === "loading" ? (
          <Badge tone="neutral">Checking API...</Badge>
        ) : (
          <Badge tone="warning">Backend Offline</Badge>
        )}
      </div>

      <StateBlock
        eyebrow="Outlook Connection"
        title="No authorized mailbox connected yet"
        description="Connect your college Outlook account in Settings once Microsoft Entra ID credentials are configured in Phase 2. Raw source emails remain strictly owner-scoped."
        action={
          <Link
            to="/settings"
            className="inline-flex items-center rounded-[var(--radius-md)] bg-[var(--color-accent)] px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-[var(--color-accent-hover)]"
          >
            Go to Outlook Settings
          </Link>
        }
      />

      <Card>
        <div className="flex items-center justify-between border-b border-[var(--color-border-subtle)] pb-3">
          <p className="micro-label">Recent Announcements</p>
          <span className="text-xs text-[var(--color-text-muted)] tabular-nums">0 items</span>
        </div>
        <p className="pt-4 text-sm text-[var(--color-text-secondary)]">
          Verified announcements will appear here after mailbox ingestion and extraction are
          enabled in Phases 2–3.
        </p>
      </Card>
    </div>
  );
}
