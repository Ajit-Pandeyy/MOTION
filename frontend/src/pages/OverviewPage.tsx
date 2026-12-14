import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { DashboardShellContext } from "../components/layout/DashboardShell";
import { ActivitySnapshot } from "../components/overview/ActivitySnapshot";
import { NextMovesSection } from "../components/overview/NextMovesSection";
import { OverviewGreeting } from "../components/overview/OverviewGreeting";
import { PickedForYouSection } from "../components/overview/PickedForYouSection";
import { RecentCampusSection } from "../components/overview/RecentCampusSection";
import { StateBlock } from "../components/ui/StateBlock";
import {
  buildPersonalizedOverview,
  DEFAULT_STUDENT_PROFILE,
  MOCK_STUDENT_PROFILES,
} from "../data/mockProfile";

interface OverviewPageProps {
  ctx: DashboardShellContext;
}

export function OverviewPage({ ctx }: OverviewPageProps) {
  const [profileId, setProfileId] = useState(DEFAULT_STUDENT_PROFILE.id);

  const activeProfile = useMemo(() => {
    if (ctx.isAuthenticated && ctx.profile) {
      const first = ctx.profile.full_name.trim().split(/\s+/)[0] || "Student";
      const prefInterests = ctx.preferences
        ? [
            ...ctx.preferences.opportunity_interests,
            ...ctx.preferences.technology_interests,
            ...ctx.preferences.career_domains,
          ]
        : [];
      return {
        id: "authenticated-user",
        firstName: first,
        fullName: ctx.profile.full_name,
        initials: first.slice(0, 2).toUpperCase(),
        branch: ctx.profile.branch || ctx.profile.degree_program || "Student",
        yearLabel: ctx.profile.academic_year ? `Year ${ctx.profile.academic_year}` : "Academic Profile",
        semester: ctx.profile.semester || 1,
        graduationYear: ctx.profile.graduation_year || 2027,
        interests: prefInterests.length > 0 ? prefInterests : ["Campus Updates"],
      };
    }
    return MOCK_STUDENT_PROFILES.find((p) => p.id === profileId) ?? DEFAULT_STUDENT_PROFILE;
  }, [ctx.isAuthenticated, ctx.profile, ctx.preferences, profileId]);

  const searchFiltered = useMemo(() => {
    const q = ctx.searchQuery.trim().toLowerCase();
    if (!q) return ctx.announcements;
    return ctx.announcements.filter((item) => {
      const hay = `${item.title} ${item.description} ${item.organizer} ${item.tags.join(" ")}`.toLowerCase();
      return hay.includes(q);
    });
  }, [ctx.announcements, ctx.searchQuery]);

  const overview = useMemo(
    () => buildPersonalizedOverview(searchFiltered, ctx.savedIds, activeProfile),
    [searchFiltered, ctx.savedIds, activeProfile]
  );

  return (
    <div className="mx-auto max-w-3xl space-y-7">
      <OverviewGreeting
        profile={activeProfile}
        profiles={ctx.isAuthenticated ? [activeProfile] : MOCK_STUDENT_PROFILES}
        onSwitchProfile={setProfileId}
      />

      {ctx.searchQuery.trim() ? (
        <div className="flex items-center justify-between rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] bg-[var(--color-bg-surface)] px-4 py-2.5 text-xs">
          <span className="text-[var(--color-text-secondary)]">
            Filtering Overview by <strong>“{ctx.searchQuery}”</strong>
          </span>
          <Link to="/announcements" className="font-medium text-[var(--color-accent)] hover:underline">
            Search all updates →
          </Link>
        </div>
      ) : null}

      {ctx.loading ? (
        <StateBlock
          eyebrow="Loading"
          title="Loading campus announcements"
          description="Fetching published announcements from the MOTION API."
        />
      ) : ctx.error ? (
        <StateBlock
          eyebrow="Connection Error"
          title="Unable to load announcements"
          description={ctx.error}
          action={
            <button
              type="button"
              onClick={ctx.reload}
              className="rounded-[var(--radius-md)] bg-[var(--color-accent)] px-3.5 py-2 text-xs font-medium text-white hover:bg-[var(--color-accent-hover)]"
            >
              Retry
            </button>
          }
        />
      ) : ctx.announcements.length === 0 ? (
        <StateBlock
          eyebrow="Empty"
          title="No published announcements yet"
          description="Published institutional and cohort-eligible announcements will appear here once available."
        />
      ) : (
        <>
          <ActivitySnapshot
            relevantCount={overview.relevantCount}
            upcomingDeadlinesCount={overview.upcomingDeadlinesCount}
            savedCount={overview.savedCount}
          />

          <NextMovesSection
            items={overview.nextMoves}
            savedIds={ctx.savedIds}
            onToggleSave={ctx.onToggleSave}
            onOpenDetails={ctx.onSelectAnnouncement}
          />

          <PickedForYouSection
            items={overview.pickedForYou}
            savedIds={ctx.savedIds}
            onToggleSave={ctx.onToggleSave}
            onOpenDetails={ctx.onSelectAnnouncement}
          />

          <RecentCampusSection
            items={overview.recentCampus}
            onOpenDetails={ctx.onSelectAnnouncement}
          />
        </>
      )}
    </div>
  );
}
