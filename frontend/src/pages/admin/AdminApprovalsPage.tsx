import { useCallback, useEffect, useState } from "react";
import {
  approveStudent,
  fetchAdminStudents,
  rejectStudent,
  type ApiAdminStudentSummary,
} from "../../api/admin";

export function AdminApprovalsPage() {
  const [items, setItems] = useState<ApiAdminStudentSummary[]>([]);
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<"newest" | "oldest">("newest");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selected, setSelected] = useState<ApiAdminStudentSummary | null>(null);
  const [identityConfirmed, setIdentityConfirmed] = useState(false);
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchAdminStudents(
      { q: q.trim() || undefined, account_status: "pending_approval", sort, page, page_size: 20 },
      controller.signal
    )
      .then((res) => {
        setItems(res.items);
        setTotalPages(res.pagination.total_pages);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load approval queue.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [q, sort, page]);

  useEffect(() => load(), [load]);

  const handleDecision = async (mode: "approve" | "reject") => {
    if (!selected) return;
    if (mode === "approve" && !identityConfirmed) {
      setActionError("Confirm that you have manually reviewed this applicant's identity before approving.");
      return;
    }
    setSubmitting(true);
    setActionError(null);
    try {
      if (mode === "approve") {
        await approveStudent(selected.id, reason.trim() || undefined);
      } else {
        await rejectStudent(selected.id, reason.trim() || undefined);
      }
      setSelected(null);
      setReason("");
      setIdentityConfirmed(false);
      load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-bold tracking-tight">Student Approval Queue</h2>
          <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
            Verify applicant identity manually before approving institutional access.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="search"
            value={q}
            onChange={(e) => {
              setPage(1);
              setQ(e.target.value);
            }}
            placeholder="Search name or @abes.ac.in..."
            aria-label="Search pending students"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-3 text-xs outline-none focus:border-[var(--color-border-strong)]"
          />
          <select
            value={sort}
            onChange={(e) => setSort(e.target.value as "newest" | "oldest")}
            aria-label="Sort registrations"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 text-xs outline-none"
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
          </select>
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-[var(--color-text-secondary)]">Loading pending registrations...</p>
      ) : error ? (
        <div role="alert" className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-6">
          <p className="text-sm">{error}</p>
          <button
            type="button"
            onClick={load}
            className="mt-3 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs font-medium"
          >
            Retry
          </button>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-8 text-center">
          <p className="text-sm font-medium">No pending student registrations.</p>
          <p className="mt-1 text-xs text-[var(--color-text-muted)]">All registration requests have been reviewed.</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--color-border-subtle)] text-[11px] text-[var(--color-text-muted)]">
              <tr>
                <th className="px-4 py-3 font-medium">Applicant</th>
                <th className="px-4 py-3 font-medium">Institutional Email</th>
                <th className="px-4 py-3 font-medium">Registered</th>
                <th className="px-4 py-3 text-right font-medium">Review</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--color-border-subtle)]">
              {items.map((student) => (
                <tr key={student.id} className="hover:bg-[var(--color-bg-subtle)]/50">
                  <td className="px-4 py-3 font-medium">{student.display_name}</td>
                  <td className="px-4 py-3 text-[var(--color-text-secondary)]">{student.email}</td>
                  <td className="px-4 py-3 text-[var(--color-text-muted)]">
                    {new Date(student.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => {
                        setSelected(student);
                        setIdentityConfirmed(false);
                        setReason("");
                        setActionError(null);
                      }}
                      className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--color-bg-subtle)]"
                    >
                      Review
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {totalPages > 1 && (
        <div className="flex items-center justify-end gap-2 text-xs">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
            className="rounded border border-[var(--color-border-subtle)] px-2.5 py-1 disabled:opacity-40"
          >
            Previous
          </button>
          <span className="text-[var(--color-text-muted)]">
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
            className="rounded border border-[var(--color-border-subtle)] px-2.5 py-1 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      )}

      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="dialog" aria-modal="true">
          <div className="w-full max-w-md rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] p-6">
            <h3 className="font-display text-base font-bold">Review Registration</h3>
            <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
              {selected.display_name} · {selected.email}
            </p>
            <p className="mt-2 rounded bg-[var(--color-bg-subtle)] px-3 py-2 text-[11px] text-[var(--color-text-secondary)]">
              Possession of an @abes.ac.in email address is not treated as verified identity. Confirm manual identity verification before approving.
            </p>

            {actionError && (
              <p role="alert" className="mt-3 text-xs text-red-600 dark:text-red-400">
                {actionError}
              </p>
            )}

            <label className="mt-4 flex items-start gap-2 text-xs">
              <input
                type="checkbox"
                checked={identityConfirmed}
                onChange={(e) => setIdentityConfirmed(e.target.checked)}
                className="mt-0.5"
              />
              <span>I have verified this applicant&apos;s student identity.</span>
            </label>

            <div className="mt-4">
              <label htmlFor="decision-reason" className="block text-xs font-medium text-[var(--color-text-secondary)]">
                Decision reason (optional)
              </label>
              <input
                id="decision-reason"
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g., Verified ABES student ID"
                className="mt-1 w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3 py-2 text-xs outline-none"
              />
            </div>

            <div className="mt-5 flex flex-wrap justify-end gap-2">
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleDecision("reject")}
                className="rounded-[var(--radius-md)] border border-red-500/40 px-3 py-1.5 text-xs font-medium text-red-600 dark:text-red-400"
              >
                Reject
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleDecision("approve")}
                className="rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-3 py-1.5 text-xs font-medium text-[var(--color-bg-canvas)] disabled:opacity-50"
              >
                Approve Account
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
