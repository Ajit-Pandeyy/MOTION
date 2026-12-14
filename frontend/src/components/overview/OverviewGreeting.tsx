import { getGreetingByHour, type StudentProfile } from "../../data/mockProfile";

interface OverviewGreetingProps {
  profile: StudentProfile;
  profiles: StudentProfile[];
  onSwitchProfile: (profileId: string) => void;
}

export function OverviewGreeting({
  profile,
  profiles,
  onSwitchProfile,
}: OverviewGreetingProps) {
  const greeting = getGreetingByHour(new Date().getHours());

  return (
    <section
      aria-labelledby="overview-greeting-heading"
      className="border-b border-[var(--color-border-subtle)] pb-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="micro-label">Overview · Stay in the motion</p>
          <h1
            id="overview-greeting-heading"
            style={{ fontFamily: "var(--font-display)" }}
            className="mt-2 text-2xl font-semibold tracking-[-0.025em] text-[var(--color-text-primary)] sm:text-[28px]"
          >
            {greeting}, {profile.firstName}.
          </h1>
          <p className="mt-1.5 text-sm text-[var(--color-text-secondary)]">
            Your campus. Your opportunities. Your next move.
          </p>
        </div>

        {/* Mock Profile Switcher for Preview Validation */}
        <div className="flex items-center gap-2">
          <label htmlFor="mock-profile-select" className="text-[11px] text-[var(--color-text-muted)]">
            Preview as
          </label>
          <select
            id="mock-profile-select"
            value={profile.id}
            onChange={(e) => onSwitchProfile(e.target.value)}
            className="rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-primary)] focus:border-[var(--color-border-strong)] focus:outline-none"
          >
            {profiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.firstName} ({p.branch})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Academic Context & Selected Interests */}
      <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded-[var(--radius-full)] bg-[var(--color-pastel-blue)] px-2.5 py-1 font-medium text-[var(--color-text-primary)]">
          {profile.branch}
        </span>
        <span className="rounded-[var(--radius-full)] bg-[var(--color-bg-subtle)] px-2.5 py-1 text-[var(--color-text-secondary)]">
          {profile.yearLabel} · Sem {profile.semester}
        </span>
        <span className="text-[var(--color-text-muted)]" aria-hidden="true">
          ·
        </span>
        {profile.interests.map((interest) => (
          <span
            key={interest}
            className="rounded-[var(--radius-full)] border border-[var(--color-border-subtle)] px-2.5 py-0.5 text-[11px] text-[var(--color-text-secondary)]"
          >
            {interest}
          </span>
        ))}
      </div>
    </section>
  );
}
