import { useCallback, useEffect, useMemo, useState } from "react";
import { fetchAnnouncements, type ApiPaginationMeta } from "../api/announcements";
import { fetchRecommendationsFeed } from "../api/recommendations";
import { AnnouncementCard } from "../components/announcements/AnnouncementCard";
import type { DashboardShellContext } from "../components/layout/DashboardShell";
import { StateBlock } from "../components/ui/StateBlock";
import { CATEGORY_META, type AnnouncementCategorySlug, type AnnouncementItem } from "../types/announcement";

type FeedTab = "for_me" | "all" | "deadlines";
type SortOrder = "newest" | "deadline_asc";

interface DashboardPageProps {
  ctx: DashboardShellContext;
  forcedCategory?: AnnouncementCategorySlug;
  savedOnly?: boolean;
  heading?: string;
  subtitle?: string;
}

export function DashboardPage({
  ctx,
  forcedCategory,
  savedOnly = false,
  heading = "All Updates",
  subtitle = "Browse all published announcements across every category.",
}: DashboardPageProps) {
  const [activeTab, setActiveTab] = useState<FeedTab>(forcedCategory || savedOnly ? "all" : "for_me");
  const [selectedCategory, setSelectedCategory] = useState<AnnouncementCategorySlug | "all">("all");
  const [sortOrder, setSortOrder] = useState<SortOrder>("newest");
  const [page, setPage] = useState(1);

  const [apiItems, setApiItems] = useState<AnnouncementItem[]>([]);
  const [reasonsById, setReasonsById] = useState<Record<string, string>>({});
  const [pagination, setPagination] = useState<ApiPaginationMeta | null>(null);
  const [loading, setLoading] = useState(!savedOnly);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const effectiveCategory = forcedCategory ?? (selectedCategory === "all" ? undefined : selectedCategory);

  const triggerReload = useCallback(() => {
    setReloadTick((t) => t + 1);
  }, []);

  // Reset page when filters change
  useEffect(() => {
    setPage(1);
  }, [effectiveCategory, activeTab, sortOrder, ctx.searchQuery]);

  useEffect(() => {
    if (savedOnly) return;

    const controller = new AbortController();
    setLoading(true);
    setError(null);

    if (activeTab === "for_me" && !forcedCategory) {
      fetchRecommendationsFeed(
        {
          page,
          pageSize: 20,
          category: effectiveCategory,
          q: ctx.searchQuery.trim() || undefined,
        },
        controller.signal
      )
        .then((res) => {
          setApiItems(res.items.map((r) => r.item));
          const map: Record<string, string> = {};
          for (const entry of res.items) {
            if (entry.reasons.length > 0) {
              map[entry.item.id] = entry.reasons[0];
            }
          }
          setReasonsById(map);
          setPagination(res.pagination);
          setLoading(false);
        })
        .catch((err: unknown) => {
          if (controller.signal.aborted) return;
          setError(err instanceof Error ? err.message : "Failed to load personalized feed.");
          setLoading(false);
        });
    } else {
      fetchAnnouncements(
        {
          q: ctx.searchQuery.trim() || undefined,
          category: effectiveCategory,
          upcoming_only: activeTab === "deadlines",
          sort: sortOrder,
          page,
          page_size: 20,
        },
        controller.signal
      )
        .then((res) => {
          setApiItems(res.items);
          setReasonsById({});
          setPagination(res.pagination);
          setLoading(false);
        })
        .catch((err: unknown) => {
          if (controller.signal.aborted) return;
          setError(err instanceof Error ? err.message : "Failed to load announcements.");
          setLoading(false);
        });
    }

    return () => controller.abort();
  }, [savedOnly, forcedCategory, ctx.searchQuery, effectiveCategory, activeTab, sortOrder, page, reloadTick]);

  const savedFiltered = useMemo(() => {
    if (!savedOnly) return [];
    const source = ctx.isAuthenticated ? ctx.bookmarks : ctx.announcements.filter((i) => ctx.savedIds.includes(i.id));
    const q = ctx.searchQuery.trim().toLowerCase();
    return source.filter((item) => {
      if (q) {
        const hay = `${item.title} ${item.description} ${item.organizer} ${item.tags.join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [savedOnly, ctx.isAuthenticated, ctx.bookmarks, ctx.announcements, ctx.savedIds, ctx.searchQuery]);

  const displayedItems = savedOnly ? savedFiltered : apiItems;
  const isLoading = savedOnly ? (ctx.isAuthenticated ? ctx.bookmarksLoading : ctx.loading) : loading;
  const activeError = savedOnly ? (ctx.bookmarks.length === 0 ? ctx.bookmarkError : null) : error;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      {/* Page Heading & Intro */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[var(--color-text-primary)]">
            {heading}
          </h1>
          <p className="mt-1 text-[13px] text-[var(--color-text-secondary)]">{subtitle}</p>
        </div>
        {savedOnly && !ctx.isAuthenticated ? (
          <span className="rounded-[var(--radius-full)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 py-1 text-[11px] text-[var(--color-text-muted)]">
            Saved locally (unauthenticated preview)
          </span>
        ) : null}
      </div>

      {/* Feed Navigation & Sort Controls */}
      {!forcedCategory && !savedOnly ? (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border-subtle)] pb-3">
          <div className="tactile-recessed flex items-center gap-1 rounded-[var(--radius-md)] p-1" role="tablist" aria-label="Feed view">
            {(
              [
                { id: "for_me", label: "For Me" },
                { id: "all", label: "All Campus" },
                { id: "deadlines", label: "Upcoming Only" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={activeTab === tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`motion-press rounded-[var(--radius-sm)] px-3 py-1.5 text-xs font-medium transition-all duration-200 ${
                  activeTab === tab.id
                    ? "tactile-selected text-[var(--color-text-primary)]"
                    : "text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-3">
            {activeTab === "for_me" ? (
              <span className="text-[11px] font-medium text-[var(--color-text-muted)]">Relevance ranked</span>
            ) : (
              <>
                <label htmlFor="feed-sort" className="sr-only">
                  Sort announcements
                </label>
                <select
                  id="feed-sort"
                  value={sortOrder}
                  onChange={(e) => setSortOrder(e.target.value as SortOrder)}
                  className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 py-1 text-xs text-[var(--color-text-primary)]"
                >
                  <option value="newest">Newest first</option>
                  <option value="deadline_asc">Earliest deadline</option>
                </select>
              </>
            )}
            <span className="text-xs text-[var(--color-text-muted)] tabular-nums">
              {pagination ? `${pagination.total_items} items` : `${displayedItems.length} items`}
            </span>
          </div>
        </div>
      ) : null}

      {/* Category Filter Pills */}
      {!forcedCategory && !savedOnly ? (
        <div className="flex flex-wrap gap-1.5" aria-label="Category filters">
          <button
            type="button"
            onClick={() => setSelectedCategory("all")}
            className={`rounded-[var(--radius-full)] px-3 py-1 text-xs font-medium transition-colors ${
              selectedCategory === "all"
                ? "bg-[var(--color-text-primary)] text-[var(--color-bg-canvas)]"
                : "bg-[var(--color-bg-subtle)] text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]"
            }`}
          >
            All Categories
          </button>
          {(Object.keys(CATEGORY_META) as AnnouncementCategorySlug[]).map((slug) => (
            <button
              key={slug}
              type="button"
              onClick={() => setSelectedCategory(slug)}
              className={`rounded-[var(--radius-full)] px-3 py-1 text-xs font-medium transition-colors ${
                selectedCategory === slug
                  ? "bg-[var(--color-text-primary)] text-[var(--color-bg-canvas)]"
                  : "bg-[var(--color-bg-subtle)] text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]"
              }`}
            >
              {CATEGORY_META[slug].shortLabel}
            </button>
          ))}
        </div>
      ) : null}

      {/* Announcement Feed States */}
      {isLoading ? (
        <StateBlock
          eyebrow="Loading"
          title="Loading announcements"
          description="Fetching announcements from the MOTION backend."
        />
      ) : activeError ? (
        <StateBlock
          eyebrow="Error"
          title="Failed to load announcements"
          description={activeError}
          action={
            <button
              type="button"
              onClick={savedOnly ? ctx.reload : triggerReload}
              className="rounded-[var(--radius-md)] bg-[var(--color-accent)] px-3.5 py-2 text-xs font-medium text-white hover:bg-[var(--color-accent-hover)]"
            >
              Retry
            </button>
          }
        />
      ) : displayedItems.length === 0 ? (
        <StateBlock
          eyebrow="No matches"
          title="No announcements match the current view"
          description={
            savedOnly
              ? "Bookmark announcements from Overview or All Updates to pin them here."
              : "Try clearing your search filter or switching categories."
          }
        />
      ) : (
        <div className="space-y-3">
          {displayedItems.map((item) => (
            <div key={item.id} className="space-y-1">
              <AnnouncementCard
                item={item}
                isSaved={ctx.savedIds.includes(item.id)}
                onToggleSave={ctx.onToggleSave}
                onOpenDetails={ctx.onSelectAnnouncement}
              />
              {activeTab === "for_me" && !forcedCategory && !savedOnly && reasonsById[item.id] ? (
                <p className="px-1 text-[11px] text-[var(--color-text-muted)]">{reasonsById[item.id]}</p>
              ) : null}
            </div>
          ))}
        </div>
      )}

      {/* Pagination Controls */}
      {!savedOnly && pagination && pagination.total_pages > 1 ? (
        <div className="flex items-center justify-between border-t border-[var(--color-border-subtle)] pt-4 text-xs">
          <button
            type="button"
            disabled={!pagination.has_prev}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 disabled:opacity-40"
          >
            Previous
          </button>
          <span className="text-[var(--color-text-muted)] tabular-nums">
            Page {pagination.page} of {pagination.total_pages}
          </span>
          <button
            type="button"
            disabled={!pagination.has_next}
            onClick={() => setPage((p) => p + 1)}
            className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-3 py-1.5 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      ) : null}
    </div>
  );
}
