import { useCallback, useEffect, useState } from "react";
import {
  fetchAdminAnnouncementMedia,
  fetchAdminAnnouncements,
  unpublishAdminAnnouncement,
  updateAdminAnnouncementMedia,
  type ApiAdminAnnouncement,
  type ApiCandidateMediaItem,
} from "../../api/admin";
import { MediaPickerSection } from "../../components/admin/MediaPickerSection";
import { CATEGORY_META, type AnnouncementCategorySlug } from "../../types/announcement";

export function AdminAnnouncementsPage() {
  const [items, setItems] = useState<ApiAdminAnnouncement[]>([]);
  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("published");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [visibilityFilter, setVisibilityFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const [mediaTarget, setMediaTarget] = useState<ApiAdminAnnouncement | null>(null);
  const [mediaAvailable, setMediaAvailable] = useState<ApiCandidateMediaItem[]>([]);
  const [mediaSelectedIds, setMediaSelectedIds] = useState<string[]>([]);
  const [mediaPrimaryId, setMediaPrimaryId] = useState<string | null>(null);
  const [mediaLoading, setMediaLoading] = useState(false);
  const [mediaSaving, setMediaSaving] = useState(false);

  const load = useCallback(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchAdminAnnouncements(
      {
        q: q.trim() || undefined,
        publication_status: statusFilter || undefined,
        category: categoryFilter || undefined,
        visibility: visibilityFilter || undefined,
        page: 1,
        page_size: 25,
      },
      controller.signal
    )
      .then((res) => {
        setItems(res.items);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load announcements.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [q, statusFilter, categoryFilter, visibilityFilter]);

  useEffect(() => load(), [load]);

  const handleUnpublish = async (id: string) => {
    setBusyId(id);
    try {
      await unpublishAdminAnnouncement(id, "Unpublished by administrator");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to unpublish.");
    } finally {
      setBusyId(null);
    }
  };

  const openMediaManager = async (a: ApiAdminAnnouncement) => {
    setMediaTarget(a);
    setMediaLoading(true);
    try {
      const res = await fetchAdminAnnouncementMedia(a.id);
      setMediaAvailable(res.available);
      setMediaSelectedIds(res.selected.map((m) => m.media_asset_id));
      setMediaPrimaryId(res.selected.find((m) => m.is_primary)?.media_asset_id ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load announcement media.");
      setMediaTarget(null);
    } finally {
      setMediaLoading(false);
    }
  };

  const saveAnnouncementMedia = async () => {
    if (!mediaTarget) return;
    setMediaSaving(true);
    try {
      await updateAdminAnnouncementMedia(mediaTarget.id, mediaSelectedIds, mediaPrimaryId);
      setMediaTarget(null);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save media selection.");
    } finally {
      setMediaSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-bold tracking-tight">Published Announcements</h2>
          <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
            Search, inspect, and unpublish canonical announcements without losing provenance.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search title..."
            aria-label="Search published announcements"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-3 text-xs outline-none"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter publication status"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 text-xs outline-none"
          >
            <option value="">All statuses</option>
            <option value="published">Published</option>
            <option value="unpublished">Unpublished</option>
          </select>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            aria-label="Filter category"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 text-xs outline-none"
          >
            <option value="">All categories</option>
            {(Object.keys(CATEGORY_META) as AnnouncementCategorySlug[]).map((slug) => (
              <option key={slug} value={slug}>
                {CATEGORY_META[slug].label}
              </option>
            ))}
          </select>
          <select
            value={visibilityFilter}
            onChange={(e) => setVisibilityFilter(e.target.value)}
            aria-label="Filter visibility"
            className="h-8 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 text-xs outline-none"
          >
            <option value="">All visibility</option>
            <option value="PUBLIC">PUBLIC</option>
            <option value="COHORT">COHORT</option>
            <option value="PERSONAL">PERSONAL</option>
          </select>
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-[var(--color-text-secondary)]">Loading announcements...</p>
      ) : error ? (
        <div role="alert" className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-6">
          <p className="text-sm">{error}</p>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-8 text-center">
          <p className="text-sm font-medium">No announcements match these filters.</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--color-border-subtle)] text-[11px] text-[var(--color-text-muted)]">
              <tr>
                <th className="px-4 py-3 font-medium">Title</th>
                <th className="px-4 py-3 font-medium">Category</th>
                <th className="px-4 py-3 font-medium">Visibility</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 text-right font-medium">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--color-border-subtle)]">
              {items.map((a) => (
                <tr key={a.id} className="hover:bg-[var(--color-bg-subtle)]/50">
                  <td className="px-4 py-3 font-medium">{a.title}</td>
                  <td className="px-4 py-3 text-[var(--color-text-secondary)]">
                    {CATEGORY_META[a.category]?.label ?? a.category}
                  </td>
                  <td className="px-4 py-3">{a.visibility}</td>
                  <td className="px-4 py-3">{a.publication_status}</td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => void openMediaManager(a)}
                        className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] hover:bg-[var(--color-bg-subtle)]"
                      >
                        Media ({a.media?.length ?? 0})
                      </button>
                      {a.publication_status === "published" ? (
                        <button
                          type="button"
                          disabled={busyId === a.id}
                          onClick={() => void handleUnpublish(a.id)}
                          className="rounded-[var(--radius-md)] border border-red-500/40 px-3 py-1 text-xs font-medium text-red-600 dark:text-red-400"
                        >
                          Unpublish
                        </button>
                      ) : (
                        <span className="text-[11px] text-[var(--color-text-muted)]">Unpublished</span>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {mediaTarget ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Manage announcement media"
        >
          <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] p-6 shadow-[var(--shadow-elevated)]">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="font-display text-base font-bold">Manage Announcement Media</h3>
                <p className="mt-0.5 text-xs text-[var(--color-text-secondary)]">{mediaTarget.title}</p>
              </div>
              <button
                type="button"
                onClick={() => setMediaTarget(null)}
                className="rounded border border-[var(--color-border-subtle)] px-2.5 py-1 text-xs"
              >
                Close
              </button>
            </div>

            {mediaLoading ? (
              <p className="mt-4 text-xs text-[var(--color-text-secondary)]">Loading extracted media...</p>
            ) : (
              <MediaPickerSection
                items={mediaAvailable}
                selectedIds={mediaSelectedIds}
                primaryId={mediaPrimaryId}
                onChange={(sel, pri) => {
                  setMediaSelectedIds(sel);
                  setMediaPrimaryId(pri);
                }}
              />
            )}

            <div className="mt-5 flex justify-end gap-2 border-t border-[var(--color-border-subtle)] pt-4">
              <button
                type="button"
                onClick={() => setMediaTarget(null)}
                className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={mediaLoading || mediaSaving}
                onClick={() => void saveAnnouncementMedia()}
                className="rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-4 py-1.5 text-xs font-medium text-[var(--color-bg-canvas)] disabled:opacity-50"
              >
                {mediaSaving ? "Saving..." : "Save Media"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
