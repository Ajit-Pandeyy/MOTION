import { useCallback, useEffect, useState } from "react";
import {
  approveStudent,
  fetchAdminStudentDetail,
  fetchAdminStudents,
  initiateStudentPasswordReset,
  reactivateStudent,
  suspendStudent,
  verifyStudentCohort,
  type ApiAdminStudentDetail,
  type ApiAdminStudentSummary,
  type ApiPasswordRecoveryInit,
} from "../../api/admin";

export function AdminStudentsPage() {
  const [items, setItems] = useState<ApiAdminStudentSummary[]>([]);
  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [detail, setDetail] = useState<ApiAdminStudentDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [actionBusy, setActionBusy] = useState(false);

  // Cohort verification form state
  const [degreeProgram, setDegreeProgram] = useState("");
  const [branch, setBranch] = useState("");
  const [academicYear, setAcademicYear] = useState("");
  const [semester, setSemester] = useState("");
  const [graduationYear, setGraduationYear] = useState("");
  const [cohortVerified, setCohortVerified] = useState(false);

  // Password recovery state (ephemeral, cleared on close)
  const [recoveryConfirmed, setRecoveryConfirmed] = useState(false);
  const [recoveryResult, setRecoveryResult] = useState<ApiPasswordRecoveryInit | null>(null);
  const [copied, setCopied] = useState(false);

  const load = useCallback(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchAdminStudents(
      { q: q.trim() || undefined, account_status: statusFilter || undefined, page, page_size: 20 },
      controller.signal
    )
      .then((res) => {
        setItems(res.items);
        setTotalPages(res.pagination.total_pages);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load students.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [q, statusFilter, page]);

  useEffect(() => load(), [load]);

  const openDetail = async (id: string) => {
    setDetailError(null);
    setRecoveryConfirmed(false);
    setRecoveryResult(null);
    setCopied(false);
    try {
      const d = await fetchAdminStudentDetail(id);
      setDetail(d);
      setDegreeProgram(d.degree_program ?? "");
      setBranch(d.branch ?? "");
      setAcademicYear(d.academic_year ? String(d.academic_year) : "");
      setSemester(d.semester ? String(d.semester) : "");
      setGraduationYear(d.graduation_year ? String(d.graduation_year) : "");
      setCohortVerified(d.cohort_verified);
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : "Failed to load student details.");
    }
  };

  const closeDetail = () => {
    setDetail(null);
    setRecoveryResult(null);
    setRecoveryConfirmed(false);
    setCopied(false);
  };

  const runStatusAction = async (fn: (id: string, reason?: string) => Promise<ApiAdminStudentDetail>) => {
    if (!detail) return;
    setActionBusy(true);
    setDetailError(null);
    try {
      const updated = await fn(detail.id);
      setDetail(updated);
      load();
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : "Status update failed.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleCohortSave = async () => {
    if (!detail) return;
    setActionBusy(true);
    setDetailError(null);
    try {
      const updated = await verifyStudentCohort(detail.id, {
        degree_program: degreeProgram.trim() || null,
        branch: branch.trim() || null,
        academic_year: academicYear ? Number(academicYear) : null,
        semester: semester ? Number(semester) : null,
        graduation_year: graduationYear ? Number(graduationYear) : null,
        cohort_verified: cohortVerified,
      });
      setDetail(updated);
      load();
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : "Cohort verification failed.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleGenerateReset = async () => {
    if (!detail) return;
    if (!recoveryConfirmed) {
      setDetailError("Confirm the student's identity before generating a recovery token.");
      return;
    }
    setActionBusy(true);
    setDetailError(null);
    try {
      const res = await initiateStudentPasswordReset(detail.id);
      setRecoveryResult(res);
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : "Failed to generate reset token.");
    } finally {
      setActionBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-bold tracking-tight">Student Management</h2>
          <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
            Manage account status, verify academic cohort eligibility, and assist with password recovery.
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
            placeholder="Search name or email..."
            aria-label="Search students"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-3 text-xs outline-none"
          />
          <select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
            aria-label="Filter by account status"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 text-xs outline-none"
          >
            <option value="">All statuses</option>
            <option value="pending_approval">Pending approval</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
            <option value="suspended">Suspended</option>
          </select>
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-[var(--color-text-secondary)]">Loading students...</p>
      ) : error ? (
        <div role="alert" className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-6">
          <p className="text-sm">{error}</p>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-8 text-center">
          <p className="text-sm font-medium">No matching student accounts.</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--color-border-subtle)] text-[11px] text-[var(--color-text-muted)]">
              <tr>
                <th className="px-4 py-3 font-medium">Student</th>
                <th className="px-4 py-3 font-medium">Email</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Cohort</th>
                <th className="px-4 py-3 text-right font-medium">Manage</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--color-border-subtle)]">
              {items.map((s) => (
                <tr key={s.id} className="hover:bg-[var(--color-bg-subtle)]/50">
                  <td className="px-4 py-3 font-medium">{s.display_name}</td>
                  <td className="px-4 py-3 text-[var(--color-text-secondary)]">{s.email}</td>
                  <td className="px-4 py-3">
                    <span className="rounded-full border border-[var(--color-border-subtle)] px-2 py-0.5 text-[10px] font-medium">
                      {s.account_status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-[var(--color-text-secondary)]">
                    {s.cohort_verified ? `Verified (${s.branch ?? "—"})` : "Unverified"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => void openDetail(s.id)}
                      className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--color-bg-subtle)]"
                    >
                      Details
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

      {detail && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/50" role="dialog" aria-modal="true">
          <div className="h-full w-full max-w-lg overflow-y-auto border-l border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] p-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="font-display text-lg font-bold">{detail.display_name}</h3>
                <p className="text-xs text-[var(--color-text-secondary)]">{detail.email}</p>
              </div>
              <button
                type="button"
                onClick={closeDetail}
                className="rounded border border-[var(--color-border-subtle)] px-2.5 py-1 text-xs"
              >
                Close
              </button>
            </div>

            {detailError && (
              <div role="alert" className="mt-4 rounded bg-red-500/10 px-3 py-2 text-xs text-red-600 dark:text-red-400">
                {detailError}
              </div>
            )}

            <section className="mt-5 space-y-3 border-t border-[var(--color-border-subtle)] pt-4">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
                Account Status: {detail.account_status}
              </h4>
              {detail.decision_reason && (
                <p className="text-xs text-[var(--color-text-secondary)]">Last reason: {detail.decision_reason}</p>
              )}
              <div className="flex flex-wrap gap-2">
                {detail.account_status === "rejected" && (
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => void runStatusAction(approveStudent)}
                    className="rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-3 py-1.5 text-xs font-medium text-[var(--color-bg-canvas)]"
                  >
                    Approve Rejected Account
                  </button>
                )}
                {(detail.account_status === "approved" || detail.account_status === "pending_approval") && (
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => void runStatusAction(suspendStudent)}
                    className="rounded-[var(--radius-md)] border border-red-500/40 px-3 py-1.5 text-xs font-medium text-red-600 dark:text-red-400"
                  >
                    Suspend Account
                  </button>
                )}
                {detail.account_status === "suspended" && (
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => void runStatusAction(reactivateStudent)}
                    className="rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-3 py-1.5 text-xs font-medium text-[var(--color-bg-canvas)]"
                  >
                    Reactivate Account
                  </button>
                )}
              </div>
            </section>

            <section className="mt-6 space-y-3 border-t border-[var(--color-border-subtle)] pt-4">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
                Academic Cohort Verification
              </h4>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Degree</label>
                  <input
                    type="text"
                    value={degreeProgram}
                    onChange={(e) => setDegreeProgram(e.target.value)}
                    placeholder="B.Tech"
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                  />
                </div>
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Branch</label>
                  <input
                    type="text"
                    value={branch}
                    onChange={(e) => setBranch(e.target.value)}
                    placeholder="CSE"
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                  />
                </div>
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Academic Year</label>
                  <input
                    type="number"
                    value={academicYear}
                    onChange={(e) => setAcademicYear(e.target.value)}
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                  />
                </div>
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Semester</label>
                  <input
                    type="number"
                    value={semester}
                    onChange={(e) => setSemester(e.target.value)}
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                  />
                </div>
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Graduation Year</label>
                  <input
                    type="number"
                    value={graduationYear}
                    onChange={(e) => setGraduationYear(e.target.value)}
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                  />
                </div>
              </div>
              <label className="flex items-center gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={cohortVerified}
                  onChange={(e) => setCohortVerified(e.target.checked)}
                />
                <span>Cohort eligibility verified by administrator</span>
              </label>
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => void handleCohortSave()}
                className="rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-3 py-1.5 text-xs font-medium text-[var(--color-bg-canvas)]"
              >
                Save Cohort Verification
              </button>
            </section>

            <section className="mt-6 space-y-3 border-t border-[var(--color-border-subtle)] pt-4">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
                Admin-Assisted Password Recovery
              </h4>
              <label className="flex items-start gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={recoveryConfirmed}
                  onChange={(e) => setRecoveryConfirmed(e.target.checked)}
                  className="mt-0.5"
                />
                <span>Student identity verified out-of-band before issuing single-use reset token.</span>
              </label>
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => void handleGenerateReset()}
                className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--color-bg-subtle)]"
              >
                Generate Reset Token
              </button>

              {recoveryResult && (
                <div className="space-y-2 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-3 text-xs">
                  <p className="font-medium">Single-use recovery token (shown once):</p>
                  <code className="block break-all rounded bg-[var(--color-bg-canvas)] p-2 font-mono text-[11px]">
                    {recoveryResult.reset_token}
                  </code>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] text-[var(--color-text-muted)]">
                      Expires: {new Date(recoveryResult.expires_at).toLocaleString()}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        void navigator.clipboard?.writeText(recoveryResult.reset_token);
                        setCopied(true);
                      }}
                      className="rounded border border-[var(--color-border-subtle)] px-2 py-1 text-[11px]"
                    >
                      {copied ? "Copied" : "Copy token"}
                    </button>
                  </div>
                  <p className="text-[11px] text-[var(--color-text-secondary)]">{recoveryResult.instructions}</p>
                </div>
              )}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
