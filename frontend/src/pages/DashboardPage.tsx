import { useMemo, useState } from "react";
import { AnnouncementCard } from "../components/announcements/AnnouncementCard";
import type { DashboardShellContext } from "../components/layout/DashboardShell";
import { StateBlock } from "../components/ui/StateBlock";
import { CATEGORY_META, type AnnouncementCategorySlug } from "../types/announcement";

type FeedTab = "for_you" | "latest" | "deadlines";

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
  heading = "Overview",
  subtitle = "Stay in the motion — curated campus opportunities, deadlines, and institutional updates.",
}: DashboardPageProps) {
  const [activeTab, setActiveTab] = useState<FeedTab>("for_you");
  const [selectedCategory, setSelectedCategory] = useState<AnnouncementCategorySlug | "all">("all");

  const effectiveCategory = forcedCategory ?? selectedCategory;

  const filteredAnnouncements = useMemo(() => {
    const q = ctx.searchQuery.trim().toLowerCase();
    return ctx.announcements.filter((item) => {
      if (savedOnly && !ctx.savedIds.includes(item.id)) return false;
      if (effectiveCategory !== "all" && item.category !== effectiveCategory) return false;
      if (!forcedCategory && !savedOnly) {
        if (activeTab === "for_you" && !item.isForYou) return false;
        if (activeTab === "deadlines" && !item.deadlineAt) return false;
      }
      if (q) {
        const hay = `${item.title} ${item.description} ${item.organizer} ${item.tags.join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [ctx.announcements, ctx.savedIds, ctx.searchQuery, savedOnly, effectiveCategory, forcedCategory, activeTab]);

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
        <span className="rounded-[var(--radius-full)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 py-1 text-[11px] text-[var(--color-text-muted)]">
          Mock preview data
        </span>
      </div>

      {/* Feed Navigation Tabs (Overview / All Updates) */}
      {!forcedCategory && !savedOnly ? (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border-subtle)] pb-3">
          <div className="flex items-center gap-1" role="tablist" aria-label="Feed view">
            {(
              [
                { id: "for_you", label: "For You" },
                { id: "latest", label: "Latest" },
                { id: "deadlines", label: "Upcoming Deadlines" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={activeTab === tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`rounded-[var(--radius-md)] px-3 py-1.5 text-xs font-medium transition-colors ${
                  activeTab === tab.id
                    ? "bg-[var(--color-bg-active)] text-[var(--color-text-primary)]"
                    : "text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <span className="text-xs text-[var(--color-text-muted)] tabular-nums">
            {filteredAnnouncements.length} items
          </span>
        </div>
      ) : null}

      {/* Category Filter Pills */}
      {!forcedCategory ? (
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

      {/* Announcement Feed */}
      {filteredAnnouncements.length === 0 ? (
        <StateBlock
          eyebrow="No matches"
          title="No announcements match the current view"
          description="Try clearing your search filter or switching to Latest to browse all available preview announcements."
        />
      ) : (
        <div className="space-y-3">
          {filteredAnnouncements.map((item) => (
            <AnnouncementCard
              key={item.id}
              item={item}
              isSaved={ctx.savedIds.includes(item.id)}
              onToggleSave={ctx.onToggleSave}
              onOpenDetails={ctx.onSelectAnnouncement}
            />
          ))}
        </div>
      )}
    </div>
  );
}
