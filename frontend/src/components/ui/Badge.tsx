import type { ReactNode } from "react";

type BadgeTone = "neutral" | "accent" | "pastel" | "success" | "warning" | "danger";

interface BadgeProps {
  children: ReactNode;
  tone?: BadgeTone;
}

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: "bg-[var(--color-bg-subtle)] text-[var(--color-text-secondary)]",
  accent: "bg-[var(--color-accent-tint)] text-[var(--color-accent)]",
  pastel: "bg-[var(--color-pastel-blue)] text-[var(--color-text-primary)]",
  success: "bg-[var(--color-success-tint)] text-[var(--color-success)]",
  warning: "bg-[var(--color-warning-tint)] text-[var(--color-warning)]",
  danger: "bg-[var(--color-danger-tint)] text-[var(--color-danger)]",
};

export function Badge({ children, tone = "neutral" }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-[var(--radius-full)] px-2.5 py-0.5 text-[11px] font-medium tracking-wide ${TONE_CLASSES[tone]}`}
    >
      {children}
    </span>
  );
}
