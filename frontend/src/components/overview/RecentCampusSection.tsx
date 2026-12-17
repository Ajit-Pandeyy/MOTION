import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import { CATEGORY_META, type AnnouncementItem } from "../../types/announcement";

interface RecentCampusSectionProps {
  items: AnnouncementItem[];
  onOpenDetails: (item: AnnouncementItem) => void;
}

export function RecentCampusSection({ items, onOpenDetails }: RecentCampusSectionProps) {
  return (
    <section aria-labelledby="campus-activity-heading" className="space-y-3">
      <div className="flex items-center justify-between">
        <div>
          <h2
            id="campus-activity-heading"
            style={{ fontFamily: "var(--font-display)" }}
            className="text-[15px] font-bold tracking-[-0.01em] text-[var(--color-text-primary)]"
          >
            Recent Campus Activity
          </h2>
          <p className="text-xs text-[var(--color-text-muted)]">
            Notable institutional updates across departments
          </p>
        </div>

        <Link
          to="/announcements"
          className="inline-flex items-center gap-1 text-xs font-medium text-[var(--color-accent)] hover:underline"
        >
          <span>All Updates</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
        {items.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => onOpenDetails(item)}
            className="flex min-w-0 flex-col justify-between rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-3.5 text-left transition-colors hover:border-[var(--color-border-strong)]"
          >
            <div>
              <p className="text-[11px] font-medium text-[var(--color-text-muted)]">
                {CATEGORY_META[item.category].shortLabel}
              </p>
              <p className="mt-1 line-clamp-2 text-xs font-semibold leading-snug text-[var(--color-text-primary)]">
                {item.title}
              </p>
            </div>
            <p className="mt-2.5 truncate text-[11px] text-[var(--color-text-secondary)]">
              {item.organizer}
            </p>
          </button>
        ))}
      </div>
    </section>
  );
}
