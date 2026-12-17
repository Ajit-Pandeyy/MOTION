import { useCallback, useEffect, useState } from "react";
import {
  fetchAdminCandidateDetail,
  fetchAdminCandidates,
  publishCandidate,
  reEvaluateCandidate,
  rejectCandidate,
  type ApiCandidateDetail,
  type ApiCandidateSummary,
} from "../../api/admin";
import { CATEGORY_META, type AnnouncementCategorySlug } from "../../types/announcement";
import { MediaPickerSection } from "../../components/admin/MediaPickerSection";

function toDateTimeLocal(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function AdminModerationPage() {
  const [items, setItems] = useState<ApiCandidateSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState("pending");
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [detail, setDetail] = useState<ApiCandidateDetail | null>(null);
  const [actionBusy, setActionBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  // Editable review form fields
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [organizer, setOrganizer] = useState("");
  const [category, setCategory] = useState<AnnouncementCategorySlug>("miscellaneous");
  const [subcategory, setSubcategory] = useState("");
  const [registrationUrl, setRegistrationUrl] = useState("");
  const [startAt, setStartAt] = useState("");
  const [endAt, setEndAt] = useState("");
  const [deadlineAt, setDeadlineAt] = useState("");
  const [eligibilityText, setEligibilityText] = useState("");
  const [branchesText, setBranchesText] = useState("");
  const [visibility, setVisibility] = useState<"PUBLIC" | "COHORT" | "PERSONAL">("PUBLIC");
  const [reason, setReason] = useState("");
  const [selectedMediaIds, setSelectedMediaIds] = useState<string[]>([]);
  const [primaryMediaId, setPrimaryMediaId] = useState<string | null>(null);

  const load = useCallback(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchAdminCandidates(
      { review_status: statusFilter || undefined, q: q.trim() || undefined, page: 1, page_size: 25 },
      controller.signal
    )
      .then((res) => {
        setItems(res.items);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load candidates.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [statusFilter, q]);

  useEffect(() => load(), [load]);

  const openCandidate = async (id: string) => {
    setActionError(null);
    try {
      const d = await fetchAdminCandidateDetail(id);
      setDetail(d);
      setTitle(d.title);
      setDescription(d.description ?? "");
      setOrganizer(d.organizer ?? "");
      setCategory(d.category);
      setSubcategory(d.subcategory ?? "");
      setRegistrationUrl(d.registration_url ?? "");
      setStartAt(toDateTimeLocal(d.start_at));
      setEndAt(toDateTimeLocal(d.end_at));
      setDeadlineAt(toDateTimeLocal(d.deadline_at));
      setEligibilityText(d.eligibility_text ?? "");
      setBranchesText(d.branches.join(", "));
      setVisibility("PUBLIC");
      setReason("");
      setSelectedMediaIds(d.media.filter((m) => m.is_selected).map((m) => m.media_asset_id));
      setPrimaryMediaId(d.media.find((m) => m.is_primary)?.media_asset_id ?? null);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to load candidate.");
    }
  };

  const handlePublish = async () => {
    if (!detail) return;
    setActionBusy(true);
    setActionError(null);
    try {
      const branches = branchesText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      await publishCandidate(detail.id, {
        title: title.trim(),
        description: description.trim() || null,
        organizer: organizer.trim() || null,
        category,
        subcategory: subcategory.trim() || null,
        registration_url: registrationUrl.trim() || null,
        start_at: startAt ? new Date(startAt).toISOString() : null,
        end_at: endAt ? new Date(endAt).toISOString() : null,
        deadline_at: deadlineAt ? new Date(deadlineAt).toISOString() : null,
        eligibility_text: eligibilityText.trim() || null,
        branches,
        visibility,
        reason: reason.trim() || null,
        selected_media_ids: selectedMediaIds,
        primary_media_id: primaryMediaId,
      });
      setDetail(null);
      load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to publish candidate.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleReject = async () => {
    if (!detail) return;
    setActionBusy(true);
    setActionError(null);
    try {
      await rejectCandidate(detail.id, reason.trim() || undefined);
      setDetail(null);
      load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to reject candidate.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleReEvaluate = async () => {
    if (!detail) return;
    const confirmed = window.confirm(
      "Re-evaluating will replace extracted fields (title, description, category, subcategory, dates, eligibility, and tags) from the source email while preserving your current media selections. Continue?"
    );
    if (!confirmed) return;
    setActionBusy(true);
    setActionError(null);
    try {
      const d = await reEvaluateCandidate(detail.id);
      setDetail(d);
      setTitle(d.title);
      setDescription(d.description ?? "");
      setOrganizer(d.organizer ?? "");
      setCategory(d.category);
      setSubcategory(d.subcategory ?? "");
      setRegistrationUrl(d.registration_url ?? "");
      setStartAt(toDateTimeLocal(d.start_at));
      setEndAt(toDateTimeLocal(d.end_at));
      setDeadlineAt(toDateTimeLocal(d.deadline_at));
      setEligibilityText(d.eligibility_text ?? "");
      setBranchesText(d.branches.join(", "));
      setSelectedMediaIds(d.media.filter((m) => m.is_selected).map((m) => m.media_asset_id));
      setPrimaryMediaId(d.media.find((m) => m.is_primary)?.media_asset_id ?? null);
      load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to re-evaluate candidate.");
    } finally {
      setActionBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-bold tracking-tight">Announcement Moderation</h2>
          <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
            Review extracted candidates, verify dates and eligibility, and publish approved announcements.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search candidate title..."
            aria-label="Search candidates"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-3 text-xs outline-none"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter candidate status"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 text-xs outline-none"
          >
            <option value="pending">Pending review</option>
            <option value="published">Published</option>
            <option value="rejected">Rejected</option>
          </select>
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-[var(--color-text-secondary)]">Loading moderation queue...</p>
      ) : error ? (
        <div role="alert" className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-6">
          <p className="text-sm">{error}</p>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-8 text-center">
          <p className="text-sm font-medium">No announcement candidates in this queue.</p>
        </div>
      ) : (
        <div className="space-y-2.5">
          {items.map((c) => (
            <div
              key={c.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-4"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--color-text-muted)]">
                  <span>{CATEGORY_META[c.category]?.label ?? c.category}</span>
                  <span>·</span>
                  <span>Confidence {Math.round(c.confidence * 100)}%</span>
                  <span>·</span>
                  <span>{c.review_status}</span>
                </div>
                <p className="mt-1 truncate text-sm font-semibold">{c.title}</p>
                {c.organizer && <p className="text-xs text-[var(--color-text-secondary)]">{c.organizer}</p>}
              </div>
              <button
                type="button"
                onClick={() => void openCandidate(c.id)}
                className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--color-bg-subtle)]"
              >
                Review &amp; Moderate
              </button>
            </div>
          ))}
        </div>
      )}

      {detail && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/50" role="dialog" aria-modal="true">
          <div className="motion-drawer-enter h-full w-full max-w-xl overflow-y-auto border-l border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] p-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="font-display text-lg font-bold">Moderate Candidate</h3>
                <p className="text-xs text-[var(--color-text-muted)]">
                  Status: {detail.review_status} · Confidence {Math.round(detail.confidence * 100)}%
                </p>
              </div>
              <button
                type="button"
                onClick={() => setDetail(null)}
                className="rounded border border-[var(--color-border-subtle)] px-2.5 py-1 text-xs"
              >
                Close
              </button>
            </div>

            {detail.source && (
              <div className="mt-4 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-3 text-xs">
                <p className="font-medium">Safe Source Provenance ({detail.source.source_type})</p>
                <p className="mt-1 text-[var(--color-text-secondary)]">From: {detail.source.sender_email}</p>
                <p className="text-[var(--color-text-secondary)]">Subject: {detail.source.subject}</p>
              </div>
            )}

            {actionError && (
              <div role="alert" className="mt-4 rounded bg-red-500/10 px-3 py-2 text-xs text-red-600 dark:text-red-400">
                {actionError}
              </div>
            )}

            <div className="mt-4 space-y-3 text-xs">
              <div>
                <label className="block text-[var(--color-text-secondary)]">Title</label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                />
              </div>

              <div>
                <label className="block text-[var(--color-text-secondary)]">Description</label>
                <textarea
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Category</label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value as AnnouncementCategorySlug)}
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                  >
                    {(Object.keys(CATEGORY_META) as AnnouncementCategorySlug[]).map((slug) => (
                      <option key={slug} value={slug}>
                        {CATEGORY_META[slug].label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Subcategory</label>
                  <input
                    type="text"
                    value={subcategory}
                    onChange={(e) => setSubcategory(e.target.value)}
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Event Start</label>
                  <input
                    type="datetime-local"
                    value={startAt}
                    onChange={(e) => setStartAt(e.target.value)}
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2 py-1.5"
                  />
                </div>
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Event End</label>
                  <input
                    type="datetime-local"
                    value={endAt}
                    onChange={(e) => setEndAt(e.target.value)}
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2 py-1.5"
                  />
                </div>
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Reg. Deadline</label>
                  <input
                    type="datetime-local"
                    value={deadlineAt}
                    onChange={(e) => setDeadlineAt(e.target.value)}
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2 py-1.5"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[var(--color-text-secondary)]">Registration URL</label>
                <input
                  type="url"
                  value={registrationUrl}
                  onChange={(e) => setRegistrationUrl(e.target.value)}
                  className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Eligible Branches (comma-separated)</label>
                  <input
                    type="text"
                    value={branchesText}
                    onChange={(e) => setBranchesText(e.target.value)}
                    placeholder="CSE, IT"
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                  />
                </div>
                <div>
                  <label className="block text-[var(--color-text-secondary)]">Visibility</label>
                  <select
                    value={visibility}
                    onChange={(e) => setVisibility(e.target.value as "PUBLIC" | "COHORT" | "PERSONAL")}
                    className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                  >
                    <option value="PUBLIC">PUBLIC (All approved ABES students)</option>
                    <option value="COHORT">COHORT (Restricted to verified eligible cohort)</option>
                    <option value="PERSONAL">PERSONAL (Owner only)</option>
                  </select>
                </div>
              </div>

              <p className="rounded bg-[var(--color-bg-subtle)] px-2.5 py-1.5 text-[11px] text-[var(--color-text-secondary)]">
                {visibility === "PUBLIC"
                  ? "PUBLIC makes this discoverable to all approved students. Any listed branches are used for personalization/eligibility notes without hiding the announcement."
                  : visibility === "COHORT"
                    ? "COHORT hides this from all students unless an admin has verified their matching branch/year/semester."
                    : "PERSONAL is strictly private to the owner."}
              </p>

              <div>
                <label className="block text-[var(--color-text-secondary)]">Eligibility Notes</label>
                <input
                  type="text"
                  value={eligibilityText}
                  onChange={(e) => setEligibilityText(e.target.value)}
                  className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                />
              </div>

              <div>
                <label className="block text-[var(--color-text-secondary)]">Moderation Note (optional)</label>
                <input
                  type="text"
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  className="mt-1 w-full rounded border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-2.5 py-1.5"
                />
              </div>

              <MediaPickerSection
                items={detail.media}
                selectedIds={selectedMediaIds}
                primaryId={primaryMediaId}
                onChange={(nextSelected, nextPrimary) => {
                  setSelectedMediaIds(nextSelected);
                  setPrimaryMediaId(nextPrimary);
                }}
              />
            </div>

            {detail.review_status === "pending" && (
              <div className="mt-6 flex flex-wrap justify-end gap-2 border-t border-[var(--color-border-subtle)] pt-4">
                <button
                  type="button"
                  disabled={actionBusy}
                  onClick={() => void handleReEvaluate()}
                  className="mr-auto rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)]"
                >
                  Re-evaluate
                </button>
                <button
                  type="button"
                  disabled={actionBusy}
                  onClick={() => void handleReject()}
                  className="rounded-[var(--radius-md)] border border-red-500/40 px-3 py-1.5 text-xs font-medium text-red-600 dark:text-red-400"
                >
                  Reject Candidate
                </button>
                <button
                  type="button"
                  disabled={actionBusy}
                  onClick={() => void handlePublish()}
                  className="tactile-primary rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-4 py-1.5 text-xs font-medium text-[var(--color-bg-canvas)]"
                >
                  Publish Announcement
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
