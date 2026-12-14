import { ArrowUpRight, Bookmark, Calendar } from "lucide-react";
import type { SurfacedNextMove } from "../../data/mockProfile";
import { CATEGORY_META, type AnnouncementItem } from "../../types/announcement";
import { Badge } from "../ui/Badge";

interface NextMovesSectionProps {
  items: SurfacedNextMove[];
  savedIds: string[];
  onToggleSave: (id: string) => void;
  onOpenDetails: (item: AnnouncementItem) => void;
}

export function NextMovesSection({
  items,
  savedIds,
  onToggleSave,
  onOpenDetails,
}: NextMovesSectionProps) {
  return (
    <section aria-labelledby="next-moves-heading" className="space-y-3">
      <div className="flex items-baseline justify-between">
        <div>
          <h2
            id="next-moves-heading"
            style={{ fontFamily: "var(--font-display)" }}
            className="text-[15px] font-bold tracking-[-0.01em] text-[var(--color-text-primary)]"
          >
            Your Next Moves
          </h2>
          <p className="text-xs text-[var(--color-text-muted)]">
            Prioritized actions based on your deadlines and academic profile
          </p>
        </div>
      </div>

      {items.length === 0 ? (
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-5 text-xs text-[var(--color-text-secondary)]">
          No urgent next moves right now. Browse All Updates to explore recent announcements.
        </div>
      ) : (
        <div className="space-y-2.5">
          {items.map(({ item, reason }) => {
            const isSaved = savedIds.includes(item.id);
            return (
              <article
                key={item.id}
                className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-4 transition-colors hover:border-[var(--color-border-strong)]"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="pastel">{CATEGORY_META[item.category].shortLabel}</Badge>
                      {item.deadlineLabel ? (
                        <Badge tone="warning">
                          <Calendar className="h-3 w-3" aria-hidden="true" />
                          <span className="tabular-nums">Due {item.deadlineLabel}</span>
                        </Badge>
                      ) : null}
                    </div>
                    <h3 className="mt-2 text-sm font-semibold text-[var(--color-text-primary)]">
                      <button
                        type="button"
                        onClick={() => onOpenDetails(item)}
                        className="text-left hover:underline"
                      >
                        {item.title}
                      </button>
                    </h3>
                    <p className="mt-1 text-xs text-[var(--color-accent)]">{reason}</p>
                  </div>

                  <div className="flex shrink-0 items-center gap-1">
                    <button
                      type="button"
                      onClick={() => onToggleSave(item.id)}
                      aria-label={isSaved ? `Remove bookmark for ${item.title}` : `Bookmark ${item.title}`}
                      aria-pressed={isSaved}
                      className={`rounded-md p-1.5 transition-colors ${
                        isSaved
                          ? "bg-[var(--color-accent-tint)] text-[var(--color-accent)]"
                          : "text-[var(--color-text-muted)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
                      }`}
                    >
                      <Bookmark className="h-4 w-4" fill={isSaved ? "currentColor" : "none"} />
                    </button>
                    <button
                      type="button"
                      onClick={() => onOpenDetails(item)}
                      aria-label={`Open details for ${item.title}`}
                      className="rounded-md p-1.5 text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
                    >
                      <ArrowUpRight className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
