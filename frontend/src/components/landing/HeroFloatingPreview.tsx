import { Bookmark, Calendar, Sparkles } from "lucide-react";
import { useRef, type MouseEvent } from "react";
import { Badge } from "../ui/Badge";

export function HeroFloatingPreview() {
  const containerRef = useRef<HTMLDivElement | null>(null);

  const handleMouseMove = (e: MouseEvent<HTMLDivElement>) => {
    const el = containerRef.current;
    if (!el) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) return;
    const rect = el.getBoundingClientRect();
    const nx = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
    const ny = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
    el.style.setProperty("--hero-rx", `${(-ny * 3.5).toFixed(2)}deg`);
    el.style.setProperty("--hero-ry", `${(nx * 4.5).toFixed(2)}deg`);
  };

  const handleMouseLeave = () => {
    const el = containerRef.current;
    if (!el) return;
    el.style.setProperty("--hero-rx", "0deg");
    el.style.setProperty("--hero-ry", "0deg");
  };

  return (
    <div
      ref={containerRef}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      className="relative mx-auto w-full max-w-md lg:max-w-none"
      style={{
        perspective: "1100px",
      }}
    >
      {/* Desktop layered floating composition */}
      <div
        className="relative hidden min-h-[360px] items-center justify-center lg:flex"
        style={{
          transform: "rotateX(var(--hero-rx, 0deg)) rotateY(var(--hero-ry, 0deg))",
          transition: "transform 240ms var(--motion-ease-standard)",
        }}
      >
        {/* Subtle monochrome grid backdrop */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-4 rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)]/70"
        />

        {/* Back-right supporting card: Picked for You */}
        <div className="motion-float-a absolute right-2 top-3 z-10 w-60 rotate-[3deg] rounded-[var(--radius-md)] border border-[var(--color-border-strong)] bg-[var(--color-bg-elevated)] p-3.5 shadow-[var(--shadow-elevated)]">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1 text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--color-text-muted)]">
              <Sparkles className="h-3 w-3 text-[var(--color-accent)]" aria-hidden="true" />
              Picked for You
            </span>
            <span className="rounded bg-[var(--color-bg-subtle)] px-1.5 py-0.5 text-[10px] font-medium tabular-nums text-[var(--color-text-secondary)]">
              94% match
            </span>
          </div>
          <p className="mt-2 text-xs font-semibold text-[var(--color-text-primary)]">
            Google Summer of Code 2026
          </p>
          <p className="mt-1 text-[11px] text-[var(--color-text-secondary)]">
            Matches Open Source &amp; Python interests
          </p>
        </div>

        {/* Prominent foreground announcement card */}
        <div className="relative z-20 w-[320px] rounded-[var(--radius-lg)] border border-[var(--color-border-strong)] bg-[var(--color-bg-elevated)] p-5 shadow-[var(--shadow-elevated)]">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <Badge tone="pastel">Hackathons &amp; Competitions</Badge>
              <Badge tone="neutral">offline</Badge>
            </div>
            <span
              aria-hidden="true"
              className="rounded-md bg-[var(--color-accent-tint)] p-1 text-[var(--color-accent)]"
            >
              <Bookmark className="h-3.5 w-3.5" fill="currentColor" />
            </span>
          </div>

          <h3 className="mt-3 text-sm font-semibold leading-snug text-[var(--color-text-primary)]">
            ABES HackNova 2026 — 36-Hour National Innovation Challenge
          </h3>
          <p className="mt-1.5 text-xs leading-relaxed text-[var(--color-text-secondary)]">
            Build AI, cloud, and campus systems with verified teams. Shortlisted teams present to industry mentors.
          </p>

          <div className="mt-3 flex flex-wrap gap-1.5">
            <span className="rounded-[var(--radius-sm)] bg-[var(--color-bg-subtle)] px-2 py-0.5 text-[10px] text-[var(--color-text-secondary)]">
              #ai-ml
            </span>
            <span className="rounded-[var(--radius-sm)] bg-[var(--color-bg-subtle)] px-2 py-0.5 text-[10px] text-[var(--color-text-secondary)]">
              #hackathon
            </span>
          </div>

          <div className="mt-3.5 flex items-center justify-between border-t border-[var(--color-border-subtle)] pt-2.5 text-[11px] text-[var(--color-text-muted)]">
            <span>Innovation Cell · ABES</span>
            <span className="inline-flex items-center gap-1 font-medium text-[var(--color-warning)] tabular-nums">
              <Calendar className="h-3 w-3" aria-hidden="true" />
              Due Dec 25
            </span>
          </div>
        </div>

        {/* Bottom-left supporting card: Upcoming Deadline */}
        <div className="motion-float-b absolute bottom-4 left-2 z-30 w-60 -rotate-[2.5deg] rounded-[var(--radius-md)] border border-[var(--color-border-strong)] bg-[var(--color-bg-elevated)] p-3.5 shadow-[var(--shadow-elevated)]">
          <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--color-text-muted)]">
            <span>Upcoming Deadline</span>
            <span className="text-[var(--color-warning)] tabular-nums">3 days left</span>
          </div>
          <p className="mt-1.5 text-xs font-semibold text-[var(--color-text-primary)]">
            Summer SWE Internship Drive
          </p>
          <p className="mt-0.5 text-[11px] text-[var(--color-text-secondary)]">
            Eligibility: B.Tech CSE / IT · 3rd Year
          </p>
        </div>
      </div>

      {/* Mobile / tablet simplified stacked composition */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:hidden">
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] p-4 shadow-[var(--shadow-card)]">
          <div className="flex items-center justify-between gap-2">
            <Badge tone="pastel">Hackathons &amp; Competitions</Badge>
            <Bookmark className="h-3.5 w-3.5 text-[var(--color-accent)]" fill="currentColor" aria-hidden="true" />
          </div>
          <p className="mt-2.5 text-sm font-semibold text-[var(--color-text-primary)]">
            ABES HackNova 2026
          </p>
          <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
            36-hour national innovation challenge · Due Dec 25
          </p>
        </div>

        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] p-4 shadow-[var(--shadow-card)]">
          <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
            <span>Picked for You</span>
            <span className="tabular-nums">94% match</span>
          </div>
          <p className="mt-2.5 text-sm font-semibold text-[var(--color-text-primary)]">
            Google Summer of Code 2026
          </p>
          <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
            Matches Open Source &amp; Python interests
          </p>
        </div>
      </div>
    </div>
  );
}
