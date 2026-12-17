import { ArrowUpRight, Bookmark } from "lucide-react";
import { CATEGORY_META, type AnnouncementItem } from "../../types/announcement";

export interface PickedForYouEntry {
  item: AnnouncementItem;
  reason?: string;
}

interface PickedForYouSectionProps {
  items: AnnouncementItem[];
  reasonsById?: Record<string, string>;
  savedIds: string[];
  onToggleSave: (id: string) => void;
  onOpenDetails: (item: AnnouncementItem) => void;
}

export function PickedForYouSection({
  items,
  reasonsById,
  savedIds,
  onToggleSave,
  onOpenDetails,
}: PickedForYouSectionProps) {
  return (
    <section aria-labelledby="picked-for-you-heading" className="space-y-3">
      <div>
        <h2
          id="picked-for-you-heading"
          style={{ fontFamily: "var(--font-display)" }}
          className="text-[15px] font-bold tracking-[-0.01em] text-[var(--color-text-primary)]"
        >
          Picked for You
        </h2>
        <p className="text-xs text-[var(--color-text-muted)]">
          Curated opportunities matching your selected topics
        </p>
      </div>

      <div className="divide-y divide-[var(--color-border-subtle)] rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)]">
        {items.length === 0 ? (
          <p className="p-4 text-xs text-[var(--color-text-secondary)]">
            No curated picks match your current search or interests.
          </p>
        ) : (
          items.map((item) => {
            const isSaved = savedIds.includes(item.id);
            return (
              <div
                key={item.id}
                className="flex items-center justify-between gap-4 px-4 py-3 transition-colors hover:bg-[var(--color-bg-subtle)]"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 text-[11px] text-[var(--color-text-muted)]">
                    <span className="font-medium text-[var(--color-text-secondary)]">
                      {CATEGORY_META[item.category].shortLabel}
                    </span>
                    <span>·</span>
                    <span className="truncate">{item.organizer}</span>
                    {item.deadlineLabel ? (
                      <>
                        <span>·</span>
                        <span className="text-[var(--color-warning)] tabular-nums">
                          Due {item.deadlineLabel}
                        </span>
                      </>
                    ) : null}
                  </div>
                  <button
                    type="button"
                    onClick={() => onOpenDetails(item)}
                    className="mt-0.5 block w-full truncate text-left text-[13px] font-medium text-[var(--color-text-primary)] hover:underline"
                  >
                    {item.title}
                  </button>
                  {reasonsById?.[item.id] ? (
                    <p className="mt-0.5 truncate text-[11px] text-[var(--color-accent)]">
                      {reasonsById[item.id]}
                    </p>
                  ) : null}
                </div>

                <div className="flex shrink-0 items-center gap-1">
                  <button
                    type="button"
                    onClick={() => onToggleSave(item.id)}
                    aria-label={isSaved ? `Remove bookmark for ${item.title}` : `Bookmark ${item.title}`}
                    aria-pressed={isSaved}
                    className={`rounded-md p-1.5 transition-colors ${
                      isSaved
                        ? "text-[var(--color-accent)]"
                        : "text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
                    }`}
                  >
                    <Bookmark className="h-3.5 w-3.5" fill={isSaved ? "currentColor" : "none"} />
                  </button>
                  <button
                    type="button"
                    onClick={() => onOpenDetails(item)}
                    aria-label={`View ${item.title}`}
                    className="rounded-md p-1.5 text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
                  >
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
