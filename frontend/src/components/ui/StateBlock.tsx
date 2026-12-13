import type { ReactNode } from "react";

interface StateBlockProps {
  title: string;
  description: string;
  action?: ReactNode;
  eyebrow?: string;
}

export function StateBlock({ title, description, action, eyebrow }: StateBlockProps) {
  return (
    <div className="rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-6 py-8 text-left">
      {eyebrow ? <p className="micro-label mb-2">{eyebrow}</p> : null}
      <h2 className="text-[15px] font-semibold tracking-tight text-[var(--color-text-primary)]">
        {title}
      </h2>
      <p className="mt-1.5 max-w-xl text-sm leading-relaxed text-[var(--color-text-secondary)]">
        {description}
      </p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
