import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchAdminOverview, type ApiAdminOverview } from "../../api/admin";

export function AdminOverviewPage() {
  const [data, setData] = useState<ApiAdminOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchAdminOverview(controller.signal)
      .then((res) => {
        setData(res);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load overview.");
        setLoading(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => load(), [load]);

  if (loading) {
    return <p className="text-sm text-[var(--color-text-secondary)]">Loading administrative overview...</p>;
  }

  if (error || !data) {
    return (
      <div role="alert" className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-6">
        <p className="text-sm font-medium">{error ?? "Unable to load overview."}</p>
        <button
          type="button"
          onClick={load}
          className="mt-3 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--color-bg-subtle)]"
        >
          Retry
        </button>
      </div>
    );
  }

  const isAdmin = data.role === "admin";
  const stats = [
    ...(isAdmin
      ? [
          { label: "Total Students", value: data.total_students ?? 0, to: "/admin/students" },
          { label: "Pending Approvals", value: data.pending_approvals ?? 0, to: "/admin/approvals" },
          { label: "Approved Students", value: data.approved_students ?? 0, to: "/admin/students" },
          { label: "Suspended Students", value: data.suspended_students ?? 0, to: "/admin/students" },
          { label: "Unverified Cohort", value: data.unverified_cohort_students ?? 0, to: "/admin/students" },
        ]
      : []),
    { label: "Pending Moderation", value: data.pending_candidates, to: "/admin/moderation" },
    { label: "Published Announcements", value: data.published_announcements, to: "/admin/announcements" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="font-display text-xl font-bold tracking-tight">Administrative Overview</h2>
        <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
          Live database counts and recent moderation/account activity.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {stats.map((st) => (
          <Link
            key={st.label}
            to={st.to}
            className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-4 transition-colors hover:border-[var(--color-border-strong)]"
          >
            <p className="text-[11px] font-medium text-[var(--color-text-muted)]">{st.label}</p>
            <p className="mt-2 font-display text-2xl font-bold tabular-nums">{st.value}</p>
          </Link>
        ))}
      </div>

      <section className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-5">
        <div className="flex items-center justify-between">
          <h3 className="font-display text-sm font-semibold">Recent Activity</h3>
          {isAdmin && (
            <Link to="/admin/audit-logs" className="text-xs text-[var(--color-text-secondary)] underline underline-offset-4">
              View full audit log
            </Link>
          )}
        </div>

        {data.recent_actions.length === 0 ? (
          <p className="mt-4 text-xs text-[var(--color-text-muted)]">No administrative actions recorded yet.</p>
        ) : (
          <ul className="mt-4 divide-y divide-[var(--color-border-subtle)]">
            {data.recent_actions.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
                <div>
                  <span className="font-medium text-[var(--color-text-primary)]">{item.action}</span>
                  <span className="ml-2 text-[var(--color-text-muted)]">
                    {item.resource_type}
                    {item.resource_id ? ` · ${item.resource_id.slice(0, 8)}` : ""}
                  </span>
                </div>
                <span className="text-[11px] text-[var(--color-text-muted)]">
                  {new Date(item.created_at).toLocaleString()}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
