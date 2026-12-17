import { ArrowUpRight, Bookmark, Calendar, Building2, Image as ImageIcon } from "lucide-react";
import type { AnnouncementItem } from "../../types/announcement";
import { CATEGORY_META } from "../../types/announcement";
import { Badge } from "../ui/Badge";

interface AnnouncementCardProps {
  item: AnnouncementItem;
  isSaved: boolean;
  onToggleSave: (id: string) => void;
  onOpenDetails: (item: AnnouncementItem) => void;
}

export function AnnouncementCard({
  item,
  isSaved,
  onToggleSave,
  onOpenDetails,
}: AnnouncementCardProps) {
  const catMeta = CATEGORY_META[item.category];

  return (
    <article className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-[var(--color-border-strong)] hover:shadow-[var(--shadow-card)]">
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="pastel">{catMeta.label}</Badge>
          {item.deadlineLabel ? (
            <Badge tone="warning">
              <Calendar className="h-3 w-3" aria-hidden="true" />
              <span className="tabular-nums">Due {item.deadlineLabel}</span>
            </Badge>
          ) : null}
          {item.mode ? <Badge tone="neutral">{item.mode}</Badge> : null}
          {item.media && item.media.length > 0 ? (
            <Badge tone="neutral">
              <ImageIcon className="h-3 w-3" aria-hidden="true" />
              <span>{item.media.length > 1 ? `${item.media.length} posters` : "Poster"}</span>
            </Badge>
          ) : null}
        </div>

        <button
          type="button"
          onClick={() => onToggleSave(item.id)}
          aria-label={isSaved ? `Remove bookmark for ${item.title}` : `Bookmark ${item.title}`}
          aria-pressed={isSaved}
          className={`motion-press rounded-md p-1.5 ${
            isSaved
              ? "motion-bookmark-pop bg-[var(--color-accent-tint)] text-[var(--color-accent)]"
              : "text-[var(--color-text-muted)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)]"
          }`}
        >
          <Bookmark className="h-4 w-4" fill={isSaved ? "currentColor" : "none"} />
        </button>
      </div>

      <h3 className="mt-3 text-[15px] font-semibold leading-snug tracking-tight text-[var(--color-text-primary)]">
        <button
          type="button"
          onClick={() => onOpenDetails(item)}
          className="text-left hover:underline"
        >
          {item.title}
        </button>
      </h3>

      <p className="mt-1.5 line-clamp-2 text-[13px] leading-relaxed text-[var(--color-text-secondary)]">
        {item.description}
      </p>

      {item.tags.length > 0 ? (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {item.tags.map((tag) => (
            <span
              key={tag}
              className="rounded-[var(--radius-sm)] bg-[var(--color-bg-subtle)] px-2 py-0.5 text-[11px] text-[var(--color-text-secondary)]"
            >
              #{tag}
            </span>
          ))}
        </div>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--color-border-subtle)] pt-3 text-xs">
        <div className="flex flex-wrap items-center gap-3 text-[var(--color-text-muted)]">
          <span className="inline-flex items-center gap-1.5 text-[var(--color-text-secondary)]">
            <Building2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{item.organizer}</span>
          </span>
          <span className="tabular-nums">Published {item.publishedAt}</span>
        </div>

        <button
          type="button"
          onClick={() => onOpenDetails(item)}
          className="group inline-flex items-center gap-1 font-medium text-[var(--color-accent)] hover:underline"
        >
          <span>Details</span>
          <ArrowUpRight className="h-3.5 w-3.5 transition-transform duration-150 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden="true" />
        </button>
      </div>
    </article>
  );
}
