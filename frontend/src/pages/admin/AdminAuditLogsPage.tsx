import { useCallback, useEffect, useState } from "react";
import { fetchAdminAuditLogs, type ApiAuditLogEntry } from "../../api/admin";

export function AdminAuditLogsPage() {
  const [items, setItems] = useState<ApiAuditLogEntry[]>([]);
  const [resourceFilter, setResourceFilter] = useState("");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchAdminAuditLogs(
      { resource_id: resourceFilter.trim() || undefined, page, page_size: 25 },
      controller.signal
    )
      .then((res) => {
        setItems(res.items);
        setTotalPages(res.pagination.total_pages);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load audit logs.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [resourceFilter, page]);

  useEffect(() => load(), [load]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-bold tracking-tight">Administrative Audit Logs</h2>
          <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
            Immutable record of account approvals, suspensions, cohort verifications, and moderation events.
          </p>
        </div>

        <input
          type="search"
          value={resourceFilter}
          onChange={(e) => {
            setPage(1);
            setResourceFilter(e.target.value);
          }}
          placeholder="Filter by resource ID..."
          aria-label="Filter by resource ID"
          className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-3 text-xs outline-none"
        />
      </div>

      {loading ? (
        <p className="text-sm text-[var(--color-text-secondary)]">Loading audit history...</p>
      ) : error ? (
        <div role="alert" className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-6">
          <p className="text-sm">{error}</p>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-8 text-center">
          <p className="text-sm font-medium">No audit records found.</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--color-border-subtle)] text-[11px] text-[var(--color-text-muted)]">
              <tr>
                <th className="px-4 py-3 font-medium">Timestamp</th>
                <th className="px-4 py-3 font-medium">Action</th>
                <th className="px-4 py-3 font-medium">Resource</th>
                <th className="px-4 py-3 font-medium">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--color-border-subtle)]">
              {items.map((entry) => (
                <tr key={entry.id}>
                  <td className="px-4 py-3 whitespace-nowrap text-[var(--color-text-muted)]">
                    {new Date(entry.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 font-medium">{entry.action}</td>
                  <td className="px-4 py-3 text-[var(--color-text-secondary)]">
                    {entry.resource_type}
                    {entry.resource_id ? ` · ${entry.resource_id.slice(0, 8)}` : ""}
                  </td>
                  <td className="px-4 py-3 text-[11px] text-[var(--color-text-secondary)]">
                    {Object.entries(entry.metadata_json)
                      .map(([k, v]) => `${k}: ${String(v)}`)
                      .join(" · ") || "—"}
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
    </div>
  );
}
