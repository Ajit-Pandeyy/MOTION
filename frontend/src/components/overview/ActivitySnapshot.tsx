import { Bookmark, Clock, Sparkles } from "lucide-react";

interface ActivitySnapshotProps {
  relevantCount: number;
  upcomingDeadlinesCount: number;
  savedCount: number;
}

export function ActivitySnapshot({
  relevantCount,
  upcomingDeadlinesCount,
  savedCount,
}: ActivitySnapshotProps) {
  const stats = [
    {
      label: "Relevant to you",
      value: relevantCount,
      hint: "Matching profile & interests",
      icon: Sparkles,
      tint: "bg-[var(--color-pastel-blue)]",
    },
    {
      label: "Approaching deadlines",
      value: upcomingDeadlinesCount,
      hint: "Actionable dates ahead",
      icon: Clock,
      tint: "bg-[var(--color-warning-tint)]",
    },
    {
      label: "Saved announcements",
      value: savedCount,
      hint: "Pinned for later",
      icon: Bookmark,
      tint: "bg-[var(--color-pastel-slate)]",
    },
  ];

  return (
    <section aria-label="Personal activity snapshot" className="grid grid-cols-1 gap-3 sm:grid-cols-3">
      {stats.map(({ label, value, hint, icon: Icon, tint }) => (
        <div
          key={label}
          className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-4 py-3.5"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[var(--color-text-secondary)]">{label}</span>
            <span className={`flex h-6 w-6 items-center justify-center rounded-md ${tint}`}>
              <Icon className="h-3.5 w-3.5 text-[var(--color-text-primary)]" aria-hidden="true" />
            </span>
          </div>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-[var(--color-text-primary)] tabular-nums">
            {value}
          </p>
          <p className="mt-0.5 text-[11px] text-[var(--color-text-muted)]">{hint}</p>
        </div>
      ))}
    </section>
  );
}
