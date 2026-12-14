import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  fetchNextMoves,
  fetchRecommendations,
  type NextMoveEntry,
  type RecommendationEntry,
} from "../api/recommendations";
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
  const [recItems, setRecItems] = useState<RecommendationEntry[]>([]);
  const [apiNextMoves, setApiNextMoves] = useState<NextMoveEntry[]>([]);
  const [recLoading, setRecLoading] = useState(false);
  const [recError, setRecError] = useState<string | null>(null);
  const [recReloadTick, setRecReloadTick] = useState(0);

  useEffect(() => {
    if (!ctx.isAuthenticated) {
      setRecItems([]);
      setApiNextMoves([]);
      setRecError(null);
      return;
    }

    const controller = new AbortController();
    setRecLoading(true);
    setRecError(null);

    Promise.all([
      fetchRecommendations(6, controller.signal),
      fetchNextMoves(3, controller.signal),
    ])
      .then(([recs, moves]) => {
        setRecItems(recs.items);
        setApiNextMoves(moves);
        setRecLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setRecError(err instanceof Error ? err.message : "Failed to load recommendations.");
        setRecLoading(false);
      });

    return () => controller.abort();
  }, [ctx.isAuthenticated, ctx.profile, ctx.preferences, ctx.savedIds.length, recReloadTick]);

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

  const fallbackOverview = useMemo(
    () => buildPersonalizedOverview(searchFiltered, ctx.savedIds, activeProfile),
    [searchFiltered, ctx.savedIds, activeProfile]
  );

  const qLower = ctx.searchQuery.trim().toLowerCase();
  const displayedNextMoves = useMemo(() => {
    if (!ctx.isAuthenticated) return fallbackOverview.nextMoves;
    return apiNextMoves
      .filter((m) =>
        !qLower || `${m.item.title} ${m.item.description} ${m.reason}`.toLowerCase().includes(qLower)
      )
      .map((m) => ({
        item: m.item,
        reason: `${m.actionLabel} · ${m.reason}`,
      }));
  }, [ctx.isAuthenticated, fallbackOverview.nextMoves, apiNextMoves, qLower]);

  const displayedPicked = useMemo(() => {
    if (!ctx.isAuthenticated) return fallbackOverview.pickedForYou;
    return recItems
      .filter((r) =>
        !qLower || `${r.item.title} ${r.item.description}`.toLowerCase().includes(qLower)
      )
      .slice(0, 4)
      .map((r) => r.item);
  }, [ctx.isAuthenticated, fallbackOverview.pickedForYou, recItems, qLower]);

  const reasonsById = useMemo(() => {
    const map: Record<string, string> = {};
    for (const r of recItems) {
      if (r.reasons.length > 0) {
        map[r.item.id] = r.reasons[0];
      }
    }
    return map;
  }, [recItems]);

  const isLoading = ctx.loading || (ctx.isAuthenticated && recLoading);
  const activeError = ctx.error || (ctx.isAuthenticated ? recError : null);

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

      {isLoading ? (
        <StateBlock
          eyebrow="Loading"
          title="Loading campus announcements"
          description="Fetching personalized recommendations and announcements from the MOTION API."
        />
      ) : activeError ? (
        <StateBlock
          eyebrow="Connection Error"
          title="Unable to load announcements"
          description={activeError}
          action={
            <button
              type="button"
              onClick={() => {
                ctx.reload();
                setRecReloadTick((t) => t + 1);
              }}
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
            relevantCount={ctx.isAuthenticated ? recItems.length : fallbackOverview.relevantCount}
            upcomingDeadlinesCount={fallbackOverview.upcomingDeadlinesCount}
            savedCount={ctx.savedIds.length}
          />

          <NextMovesSection
            items={displayedNextMoves}
            savedIds={ctx.savedIds}
            onToggleSave={ctx.onToggleSave}
            onOpenDetails={ctx.onSelectAnnouncement}
          />

          <PickedForYouSection
            items={displayedPicked}
            reasonsById={ctx.isAuthenticated ? reasonsById : undefined}
            savedIds={ctx.savedIds}
            onToggleSave={ctx.onToggleSave}
            onOpenDetails={ctx.onSelectAnnouncement}
          />

          <RecentCampusSection
            items={fallbackOverview.recentCampus}
            onOpenDetails={ctx.onSelectAnnouncement}
          />
        </>
      )}
    </div>
  );
}
