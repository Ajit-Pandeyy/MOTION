import { Bookmark, Clock, Sparkles, X } from "lucide-react";
import type { AnnouncementItem } from "../../types/announcement";
import { CATEGORY_META } from "../../types/announcement";

interface RightPanelProps {
  announcements: AnnouncementItem[];
  upcomingAnnouncements?: AnnouncementItem[];
  savedIds: string[];
  interests: string[];
  onSelectAnnouncement: (item: AnnouncementItem) => void;
  open: boolean;
  onCloseMobile: () => void;
}

export function RightPanel({
  announcements,
  upcomingAnnouncements: upcomingProp,
  savedIds,
  interests,
  onSelectAnnouncement,
  open,
  onCloseMobile,
}: RightPanelProps) {
  const upcomingDeadlines = (upcomingProp ?? announcements.filter((a) => Boolean(a.deadlineAt))).slice(0, 4);

  const recentlySaved = announcements.filter((a) => savedIds.includes(a.id)).slice(0, 3);
  const campusUpdates = announcements.filter((a) => a.isCampusUpdate).slice(0, 3);

  const panelBody = (
    <div className="space-y-6 p-4">
      <div className="flex items-center justify-between xl:hidden">
        <span className="text-xs font-semibold text-[var(--color-text-primary)]">Context</span>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close contextual panel"
          className="rounded-md p-1 text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)]"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Upcoming Deadlines */}
      <section aria-labelledby="panel-deadlines">
        <div className="mb-2.5 flex items-center justify-between">
          <h2 id="panel-deadlines" className="text-xs font-semibold text-[var(--color-text-primary)]">
            Upcoming Deadlines
          </h2>
          <Clock className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
        </div>
        <ul className="space-y-2">
          {upcomingDeadlines.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => onSelectAnnouncement(item)}
                className="w-full rounded-[var(--radius-md)] p-2 text-left transition-colors hover:bg-[var(--color-bg-subtle)]"
              >
                <p className="line-clamp-1 text-xs font-medium text-[var(--color-text-primary)]">
                  {item.title}
                </p>
                <div className="mt-1 flex items-center justify-between text-[11px]">
                  <span className="text-[var(--color-text-muted)]">
                    {CATEGORY_META[item.category].shortLabel}
                  </span>
                  <span className="font-medium text-[var(--color-warning)] tabular-nums">
                    {item.deadlineLabel}
                  </span>
                </div>
              </button>
            </li>
          ))}
        </ul>
      </section>

      {/* Recently Saved */}
      <section aria-labelledby="panel-saved" className="border-t border-[var(--color-border-subtle)] pt-4">
        <div className="mb-2.5 flex items-center justify-between">
          <h2 id="panel-saved" className="text-xs font-semibold text-[var(--color-text-primary)]">
            Recently Saved
          </h2>
          <Bookmark className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
        </div>
        {recentlySaved.length === 0 ? (
          <p className="text-xs text-[var(--color-text-muted)]">
            Bookmark items from the feed to pin them here.
          </p>
        ) : (
          <ul className="space-y-1.5">
            {recentlySaved.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => onSelectAnnouncement(item)}
                  className="w-full rounded-[var(--radius-md)] p-2 text-left transition-colors hover:bg-[var(--color-bg-subtle)]"
                >
                  <p className="line-clamp-1 text-xs font-medium text-[var(--color-text-primary)]">
                    {item.title}
                  </p>
                  <p className="mt-0.5 text-[11px] text-[var(--color-text-muted)]">
                    {item.organizer}
                  </p>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Your Interests */}
      <section aria-labelledby="panel-interests" className="border-t border-[var(--color-border-subtle)] pt-4">
        <div className="mb-2.5 flex items-center justify-between">
          <h2 id="panel-interests" className="text-xs font-semibold text-[var(--color-text-primary)]">
            Your Interests
          </h2>
          <Sparkles className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {interests.map((tag) => (
            <span
              key={tag}
              className="rounded-[var(--radius-full)] bg-[var(--color-bg-subtle)] px-2.5 py-1 text-[11px] font-medium text-[var(--color-text-secondary)]"
            >
              {tag}
            </span>
          ))}
        </div>
      </section>

      {/* Campus Updates */}
      <section aria-labelledby="panel-campus" className="border-t border-[var(--color-border-subtle)] pt-4">
        <h2 id="panel-campus" className="mb-2.5 text-xs font-semibold text-[var(--color-text-primary)]">
          Campus Updates
        </h2>
        <ul className="space-y-2">
          {campusUpdates.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => onSelectAnnouncement(item)}
                className="w-full rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-2.5 text-left transition-colors hover:border-[var(--color-border-strong)]"
              >
                <p className="line-clamp-2 text-xs font-medium leading-snug text-[var(--color-text-primary)]">
                  {item.title}
                </p>
                <p className="mt-1 text-[11px] text-[var(--color-text-muted)]">{item.organizer}</p>
              </button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );

  if (!open) return null;

  return (
    <>
      {/* Desktop Right Panel */}
      <aside
        aria-label="Contextual information panel"
        className="hidden w-72 shrink-0 border-l border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] xl:block"
      >
        {panelBody}
      </aside>

      {/* Tablet / Mobile Drawer */}
      <div className="fixed inset-0 z-40 flex justify-end xl:hidden" role="dialog" aria-modal="true" aria-label="Contextual panel">
        <div className="fixed inset-0 bg-black/35" onClick={onCloseMobile} aria-hidden="true" />
        <aside className="relative z-10 w-80 max-w-full overflow-y-auto border-l border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)]">
          {panelBody}
        </aside>
      </div>
    </>
  );
}
