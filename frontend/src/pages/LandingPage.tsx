import {
  ArrowRight,
  ArrowUpRight,
  Award,
  BellRing,
  BookOpen,
  Bookmark,
  Briefcase,
  CalendarDays,
  Clock,
  Compass,
  Trophy,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { MotionLogo, MotionMark } from "../components/brand/MotionLogo";
import { HeroFloatingPreview } from "../components/landing/HeroFloatingPreview";
import { RevealOnScroll } from "../components/motion/RevealOnScroll";
import { ThemeToggle } from "../components/ui/ThemeToggle";
import { useAuth } from "../context/AuthContext";
import { MOCK_ANNOUNCEMENTS } from "../data/mockAnnouncements";
import { DEFAULT_STUDENT_PROFILE } from "../data/mockProfile";
import { CATEGORY_META, type AnnouncementCategorySlug } from "../types/announcement";

const CORE_CATEGORIES: { slug: AnnouncementCategorySlug; summary: string; icon: LucideIcon }[] = [
  {
    slug: "student_achievements",
    summary: "Competition victories, internship offers, awards, and department recognitions.",
    icon: Award,
  },
  {
    slug: "hackathons_competitions",
    summary: "National hackathons, ideathons, coding contests, and innovation challenges.",
    icon: Trophy,
  },
  {
    slug: "internships_placements",
    summary: "Campus drives, off-campus openings, and pre-placement recruitment notices.",
    icon: Briefcase,
  },
  {
    slug: "career_opportunities",
    summary: "Open-source programs, GSoC, research fellowships, scholarships, and mentorships.",
    icon: Compass,
  },
  {
    slug: "workshops_events",
    summary: "Expert talks, alumni interactions, hands-on workshops, and technical club events.",
    icon: CalendarDays,
  },
  {
    slug: "academic",
    summary: "Seating plans, exam schedules, assessments, and semester deadlines.",
    icon: BookOpen,
  },
  {
    slug: "notices_administration",
    summary: "Official circulars, holiday notices, and campus operational updates.",
    icon: BellRing,
  },
];

const HOW_IT_WORKS = [
  {
    step: "01",
    title: "Collect",
    description:
      "Relevant campus announcements from authorized college channels are brought together in one place.",
  },
  {
    step: "02",
    title: "Understand",
    description:
      "Information is organized into clear categories, eligibility criteria, registration links, and deadlines.",
  },
  {
    step: "03",
    title: "Discover",
    description:
      "Students find updates tailored to their branch, semester, and interests without digging through threads.",
  },
];

const PERSONALIZATION_DIMENSIONS = [
  {
    label: "Branch",
    detail: "Surface drives and assessments specific to your department.",
    example: "CSE & IT → Prioritize SDE drives, coding contests & lab schedules",
  },
  {
    label: "Academic year",
    detail: "Filter opportunities relevant to 1st through final year.",
    example: "3rd Year → Surface summer internships & pre-placement talks",
  },
  {
    label: "Semester",
    detail: "Highlight semester-specific academic notices and deadlines.",
    example: "Semester 6 → Match exam seating plans & project submissions",
  },
  {
    label: "Interests",
    detail: "Prioritize hackathons, open source, research, or workshops.",
    example: "AI/ML & Open Source → Rank IMLC, GSoC & datathons higher",
  },
  {
    label: "Career goals",
    detail: "Keep internships, placements, and fellowships front and center.",
    example: "Software Engineering → Surface Next Moves with application deadlines",
  },
];

export function LandingPage() {
  const { user } = useAuth();
  const exploreTarget = user?.account_status === "approved" ? "/dashboard" : "/register";
  const previewMoves = MOCK_ANNOUNCEMENTS.slice(0, 3);
  const previewDeadlines = MOCK_ANNOUNCEMENTS.filter((a) => Boolean(a.deadlineLabel)).slice(0, 3);

  const [activeDimension, setActiveDimension] = useState(0);
  const workflowRef = useRef<HTMLDivElement | null>(null);
  const [workflowVisible, setWorkflowVisible] = useState(() => {
    if (typeof window === "undefined" || typeof IntersectionObserver === "undefined") return true;
    return window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches ?? false;
  });

  useEffect(() => {
    if (workflowVisible) return;
    const el = workflowRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setWorkflowVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setWorkflowVisible(true);
          observer.disconnect();
        }
      },
      { threshold: 0.2 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [workflowVisible]);

  return (
    <div className="min-h-screen bg-[var(--color-bg-canvas)] text-[var(--color-text-primary)]">
      {/* Section 1 — Neumorphic Top Navigation */}
      <header className="sticky top-0 z-30 pt-3">
        <div className="mx-auto max-w-6xl px-3 sm:px-6">
          <div className="neumorphic-nav flex h-14 items-center justify-between gap-2 rounded-[18px] px-3.5 sm:gap-4 sm:px-5">
          <Link to="/" aria-label="MOTION home" className="shrink-0">
            <MotionLogo markClassName="h-5 w-[22px] sm:h-6 sm:w-[27px]" wordmarkClassName="h-3.5 w-auto sm:h-4" />
          </Link>

          <nav aria-label="Landing navigation" className="hidden items-center gap-7 text-[13px] text-[var(--color-text-secondary)] md:flex">
            <a
              href="#product"
              className="relative py-1 transition-colors after:absolute after:bottom-0 after:left-0 after:h-px after:w-0 after:bg-current after:transition-all after:duration-200 hover:text-[var(--color-text-primary)] hover:after:w-full"
            >
              Product
            </a>
            <a
              href="#how-it-works"
              className="relative py-1 transition-colors after:absolute after:bottom-0 after:left-0 after:h-px after:w-0 after:bg-current after:transition-all after:duration-200 hover:text-[var(--color-text-primary)] hover:after:w-full"
            >
              How it works
            </a>
            <a
              href="#personalization"
              className="relative py-1 transition-colors after:absolute after:bottom-0 after:left-0 after:h-px after:w-0 after:bg-current after:transition-all after:duration-200 hover:text-[var(--color-text-primary)] hover:after:w-full"
            >
              For students
            </a>
          </nav>

          <div className="flex items-center gap-2 sm:gap-3">
            <ThemeToggle />

            <Link
              to="/login"
              className="motion-press hidden rounded-[var(--radius-md)] px-3 py-1.5 text-[13px] font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-bg-subtle)] hover:text-[var(--color-text-primary)] sm:inline-flex"
            >
              Sign in
            </Link>

            <Link
              to="/register"
              className="tactile-primary group inline-flex items-center gap-1.5 rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-2.5 py-2 text-xs font-medium text-[var(--color-bg-canvas)] hover:opacity-90 sm:px-3.5"
            >
              <span>Get Started</span>
              <ArrowRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden="true" />
            </Link>
          </div>
          </div>
        </div>
      </header>

      <main>
        {/* Section 2 — Asymmetrical Hero */}
        <section className="mx-auto max-w-6xl px-4 pb-16 pt-12 sm:px-6 sm:pt-20">
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12 lg:gap-10">
            <div className="lg:col-span-6">
              <p className="micro-label">YOUR CAMPUS. YOUR NEXT MOVE.</p>
              <h1
                style={{ fontFamily: "var(--font-display)" }}
                className="mt-4 text-4xl font-bold leading-[1.08] tracking-[-0.03em] text-[var(--color-text-primary)] sm:text-5xl lg:text-[54px]"
              >
                Stay ahead of what&apos;s happening.
              </h1>
              <p className="mt-5 max-w-xl text-base leading-relaxed text-[var(--color-text-secondary)] sm:text-lg">
                MOTION brings campus announcements, student opportunities, competitions, internships,
                and important deadlines into one organized space — tailored to your academic journey.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link
                  to={exploreTarget}
                  className="tactile-primary group inline-flex items-center gap-2 rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-5 py-2.5 text-sm font-medium text-[var(--color-bg-canvas)] hover:opacity-90"
                >
                  <span>Explore MOTION</span>
                  <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden="true" />
                </Link>
                <a
                  href="#how-it-works"
                  className="motion-press inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-5 py-2.5 text-sm font-medium text-[var(--color-text-primary)] hover:border-[var(--color-border-strong)]"
                >
                  <span>See how it works</span>
                </a>
              </div>
            </div>

            <div className="lg:col-span-6">
              <HeroFloatingPreview />
            </div>
          </div>
        </section>

        {/* Section 3 — Product Preview (Protected) */}
        <section id="product" className="mx-auto max-w-6xl px-4 pb-20 sm:px-6">
          <RevealOnScroll distance={10}>
            <div className="overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] shadow-[var(--shadow-elevated)]">
            {/* Preview Window Header */}
            <div className="flex items-center justify-between border-b border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-4 py-2.5 text-xs">
              <div className="flex items-center gap-2">
                <MotionMark className="h-4 w-[18px] text-[var(--color-text-primary)]" />
                <span className="font-medium text-[var(--color-text-secondary)]">
                  Workspace / Overview
                </span>
              </div>
              <span className="text-[11px] text-[var(--color-text-muted)]">
                Interactive Preview · Sample Data
              </span>
            </div>

            {/* 3-Column Miniature Mirror of Actual Dashboard */}
            <div className="grid grid-cols-1 lg:grid-cols-12">
              {/* Left Sidebar Excerpt */}
              <div className="hidden border-r border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] p-4 lg:col-span-2 lg:block">
                <p className="mb-2 text-[10px] font-medium uppercase tracking-wider text-[var(--color-text-muted)]">
                  Workspace
                </p>
                <div className="space-y-1 text-xs">
                  <div className="rounded-md bg-[var(--color-bg-active)] px-2.5 py-1.5 font-medium">
                    Overview
                  </div>
                  <div className="px-2.5 py-1.5 text-[var(--color-text-secondary)]">All Updates</div>
                  <div className="px-2.5 py-1.5 text-[var(--color-text-secondary)]">Saved</div>
                </div>
              </div>

              {/* Central Personalized Overview Excerpt */}
              <div className="p-5 sm:p-6 lg:col-span-7">
                <p className="micro-label">Personalized Overview</p>
                <p
                  style={{ fontFamily: "var(--font-display)" }}
                  className="mt-1.5 text-xl font-bold text-[var(--color-text-primary)]"
                >
                  Good afternoon, {DEFAULT_STUDENT_PROFILE.firstName}.
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
                  <span className="rounded-full bg-[var(--color-pastel-blue)] px-2.5 py-0.5 font-medium text-[var(--color-text-primary)]">
                    {DEFAULT_STUDENT_PROFILE.branch}
                  </span>
                  <span className="rounded-full bg-[var(--color-bg-subtle)] px-2.5 py-0.5 text-[var(--color-text-secondary)]">
                    {DEFAULT_STUDENT_PROFILE.yearLabel} · Sem {DEFAULT_STUDENT_PROFILE.semester}
                  </span>
                </div>

                <div className="mt-5 space-y-2.5">
                  {previewMoves.map((item) => (
                    <div
                      key={item.id}
                      className="flex items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] px-3.5 py-2.5"
                    >
                      <div className="min-w-0">
                        <p className="text-[11px] font-medium text-[var(--color-text-muted)]">
                          {CATEGORY_META[item.category].shortLabel}
                          {item.deadlineLabel ? ` · Due ${item.deadlineLabel}` : ""}
                        </p>
                        <p className="truncate text-xs font-semibold text-[var(--color-text-primary)]">
                          {item.title}
                        </p>
                      </div>
                      <Bookmark className="h-3.5 w-3.5 shrink-0 text-[var(--color-text-muted)]" aria-hidden="true" />
                    </div>
                  ))}
                </div>
              </div>

              {/* Right Contextual Panel Excerpt */}
              <div className="border-t border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] p-5 lg:col-span-3 lg:border-l lg:border-t-0">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold">Upcoming Deadlines</p>
                  <Clock className="h-3.5 w-3.5 text-[var(--color-text-muted)]" aria-hidden="true" />
                </div>
                <div className="mt-3 space-y-2.5">
                  {previewDeadlines.map((item) => (
                    <div key={item.id} className="text-xs">
                      <p className="truncate font-medium text-[var(--color-text-primary)]">
                        {item.title}
                      </p>
                      <p className="text-[11px] text-[var(--color-warning)] tabular-nums">
                        {item.deadlineLabel}
                      </p>
                    </div>
                  ))}
                </div>

                <div className="mt-5 border-t border-[var(--color-border-subtle)] pt-4">
                  <p className="text-xs font-semibold">Your Interests</p>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {DEFAULT_STUDENT_PROFILE.interests.map((tag) => (
                      <span
                        key={tag}
                        className="rounded-full bg-[var(--color-bg-subtle)] px-2 py-0.5 text-[10px] text-[var(--color-text-secondary)]"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
          </RevealOnScroll>
        </section>

        {/* Section 4 — What MOTION Brings Together */}
        <section className="border-t border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] py-20">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <RevealOnScroll className="max-w-2xl">
              <p className="micro-label">Structured Categories</p>
              <h2
                style={{ fontFamily: "var(--font-display)" }}
                className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl"
              >
                What MOTION brings together.
              </h2>
            </RevealOnScroll>

            <div className="mt-10 grid grid-cols-1 divide-y divide-[var(--color-border-subtle)] border-y border-[var(--color-border-subtle)] md:grid-cols-2 md:divide-y-0">
              {CORE_CATEGORIES.map(({ slug, summary, icon: Icon }, idx) => {
                const meta = CATEGORY_META[slug];
                return (
                  <RevealOnScroll
                    key={slug}
                    delayMs={idx * 40}
                    className={`border-[var(--color-border-subtle)] ${
                      idx % 2 === 0 ? "md:border-r" : ""
                    } ${idx < CORE_CATEGORIES.length - 1 ? "md:border-b" : ""}`}
                  >
                    <Link
                      to={`/discover/${meta.routeSlug}`}
                      className="group flex h-full items-start justify-between gap-4 py-5 transition-colors duration-200 hover:bg-[var(--color-bg-subtle)] focus-visible:bg-[var(--color-bg-subtle)] md:px-5"
                    >
                      <div className="flex items-start gap-3.5 transition-transform duration-200 group-hover:translate-x-0.5">
                        <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-[var(--radius-sm)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] text-[var(--color-text-secondary)] transition-colors group-hover:border-[var(--color-border-strong)] group-hover:text-[var(--color-text-primary)]">
                          <Icon className="h-4 w-4" aria-hidden="true" />
                        </span>
                        <div>
                          <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
                            {meta.label}
                          </h3>
                          <p className="mt-1 text-xs leading-relaxed text-[var(--color-text-secondary)]">
                            {summary}
                          </p>
                        </div>
                      </div>
                      <ArrowUpRight
                        className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-text-muted)] transition-transform duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[var(--color-text-primary)]"
                        aria-hidden="true"
                      />
                    </Link>
                  </RevealOnScroll>
                );
              })}
            </div>
          </div>
        </section>

        {/* Section 5 — How It Works */}
        <section id="how-it-works" className="border-t border-[var(--color-border-subtle)] py-20">
          <div ref={workflowRef} className="mx-auto max-w-6xl px-4 sm:px-6">
            <RevealOnScroll>
              <p className="micro-label">How It Works</p>
              <h2
                style={{ fontFamily: "var(--font-display)" }}
                className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl"
              >
                From scattered notices to clear next moves.
              </h2>
            </RevealOnScroll>

            {/* Curved connecting progression path (desktop) */}
            <div className="relative mt-10">
              <svg
                aria-hidden="true"
                viewBox="0 0 900 48"
                fill="none"
                className="mb-2 hidden h-10 w-full md:block"
                preserveAspectRatio="none"
              >
                <path
                  d="M 40 28 C 200 4, 280 44, 450 24 C 620 4, 700 42, 860 20"
                  stroke="var(--color-border-strong)"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  style={{
                    strokeDasharray: 960,
                    strokeDashoffset: workflowVisible ? 0 : 960,
                    transition: "stroke-dashoffset 850ms var(--motion-ease-editorial)",
                  }}
                />
                {[
                  { cx: 40, cy: 28 },
                  { cx: 450, cy: 24 },
                  { cx: 860, cy: 20 },
                ].map((pt, i) => (
                  <circle
                    key={i}
                    cx={pt.cx}
                    cy={pt.cy}
                    r="4"
                    fill="var(--color-bg-canvas)"
                    stroke="var(--color-text-primary)"
                    strokeWidth="1.75"
                    style={{
                      opacity: workflowVisible ? 1 : 0,
                      transition: `opacity 300ms var(--motion-ease-standard) ${200 + i * 220}ms`,
                    }}
                  />
                ))}
              </svg>

              <div className="grid grid-cols-1 gap-8 border-l border-[var(--color-border-strong)] pl-5 md:grid-cols-3 md:border-l-0 md:pl-0">
                {HOW_IT_WORKS.map((item, idx) => (
                  <RevealOnScroll
                    key={item.step}
                    delayMs={idx * 90}
                    className="relative md:border-t md:border-[var(--color-border-subtle)] md:pt-5"
                  >
                    <span className="text-xs font-semibold text-[var(--color-text-muted)] tabular-nums">
                      {item.step}
                    </span>
                    <h3 className="mt-2 text-base font-semibold text-[var(--color-text-primary)]">
                      {item.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-[var(--color-text-secondary)]">
                      {item.description}
                    </p>
                  </RevealOnScroll>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Section 6 — Personalization */}
        <section
          id="personalization"
          className="border-t border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] py-20"
        >
          <div className="mx-auto grid max-w-6xl grid-cols-1 gap-10 px-4 sm:px-6 lg:grid-cols-12">
            <RevealOnScroll className="lg:col-span-5">
              <p className="micro-label">Built for Your Journey</p>
              <h2
                style={{ fontFamily: "var(--font-display)" }}
                className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl"
              >
                See what matters without searching every email.
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-[var(--color-text-secondary)]">
                Instead of reading every forwarded thread, MOTION adapts your view to your academic
                context and personal goals.
              </p>

              <div className="mt-5 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-canvas)] p-3.5 text-xs">
                <p className="micro-label">Signal Preview · Sample</p>
                <p className="mt-1.5 font-medium text-[var(--color-text-primary)]">
                  {PERSONALIZATION_DIMENSIONS[activeDimension]?.example}
                </p>
              </div>
            </RevealOnScroll>

            <div className="divide-y divide-[var(--color-border-subtle)] border-y border-[var(--color-border-subtle)] lg:col-span-7">
              {PERSONALIZATION_DIMENSIONS.map((dim, idx) => {
                const isSelected = idx === activeDimension;
                return (
                  <button
                    key={dim.label}
                    type="button"
                    onMouseEnter={() => setActiveDimension(idx)}
                    onFocus={() => setActiveDimension(idx)}
                    onClick={() => setActiveDimension(idx)}
                    className={`flex w-full flex-col gap-1 px-3 py-4 text-left transition-colors duration-150 sm:flex-row sm:items-center sm:justify-between sm:gap-6 ${
                      isSelected ? "bg-[var(--color-bg-canvas)]" : "hover:bg-[var(--color-bg-subtle)]"
                    }`}
                  >
                    <span className="text-sm font-semibold text-[var(--color-text-primary)]">
                      {dim.label}
                    </span>
                    <span className="text-xs text-[var(--color-text-secondary)] sm:text-right">
                      {dim.detail}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </section>

        {/* Section 7 — Final CTA */}
        <section className="border-t border-[var(--color-border-subtle)] py-20">
          <RevealOnScroll className="mx-auto max-w-6xl px-4 text-left sm:px-6">
            <h2
              style={{ fontFamily: "var(--font-display)" }}
              className="text-3xl font-bold tracking-tight sm:text-4xl"
            >
              Don&apos;t miss your next opportunity.
            </h2>
            <p className="mt-3 text-base text-[var(--color-text-secondary)]">
              Stay informed. Find your next move. Stay in the motion.
            </p>
            <div className="mt-7">
              <Link
                to={exploreTarget}
                className="motion-press group inline-flex items-center gap-2 rounded-[var(--radius-md)] bg-[var(--color-text-primary)] px-5 py-2.5 text-sm font-medium text-[var(--color-bg-canvas)] hover:opacity-90"
              >
                <span>Explore MOTION</span>
                <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden="true" />
              </Link>
            </div>
          </RevealOnScroll>
        </section>
      </main>

      {/* Section 8 — Minimal Footer */}
      <footer className="border-t border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] py-10">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 px-4 sm:flex-row sm:items-center sm:px-6">
          <MotionLogo showTagline markClassName="h-6 w-[27px]" wordmarkClassName="h-4 w-auto" />

          <div className="flex flex-wrap items-center gap-5 text-xs text-[var(--color-text-secondary)]">
            <Link to="/dashboard" className="hover:text-[var(--color-text-primary)]">
              Overview
            </Link>
            <Link to="/announcements" className="hover:text-[var(--color-text-primary)]">
              All Updates
            </Link>
            <Link to="/settings" className="hover:text-[var(--color-text-primary)]">
              Settings
            </Link>
            <Link to="/typography-preview" className="hover:text-[var(--color-text-primary)]">
              Typography Preview
            </Link>
          </div>

          <p className="text-xs text-[var(--color-text-muted)]">© 2026 MOTION</p>
        </div>
      </footer>
    </div>
  );
}
