import type { ReactNode } from "react";

interface CardProps {
  children: ReactNode;
  className?: string;
}

export function Card({ children, className = "" }: CardProps) {
  return (
    <section
      className={`rounded-[var(--radius-lg)] bg-[var(--color-bg-surface)] p-5 shadow-[var(--shadow-card)] ${className}`}
    >
      {children}
    </section>
  );
}
