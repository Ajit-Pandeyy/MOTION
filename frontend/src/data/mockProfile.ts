import type { AnnouncementCategorySlug, AnnouncementItem } from "../types/announcement";

export interface StudentProfile {
  id: string;
  firstName: string;
  fullName: string;
  initials: string;
  branch: string;
  yearLabel: string;
  semester: number;
  graduationYear: number;
  interests: string[];
}

/**
 * Local mock student profiles for Phase 4 Milestone 1.1.
 * No backend profile API is called in this milestone.
 */
export const MOCK_STUDENT_PROFILES: StudentProfile[] = [
  {
    id: "profile-cse-3",
    firstName: "Ajit",
    fullName: "Ajit Pandey",
    initials: "AP",
    branch: "B.Tech CSE",
    yearLabel: "3rd Year",
    semester: 6,
    graduationYear: 2027,
    interests: ["Hackathons", "Internships", "Open Source", "AI & Systems"],
  },
  {
    id: "profile-ece-2",
    firstName: "Amisha",
    fullName: "Amisha Srivastava",
    initials: "AS",
    branch: "B.Tech ECE",
    yearLabel: "2nd Year",
    semester: 4,
    graduationYear: 2028,
    interests: ["Workshops", "Academic", "Hackathons"],
  },
];

export const DEFAULT_STUDENT_PROFILE = MOCK_STUDENT_PROFILES[0];

const INTEREST_CATEGORY_MAP: Record<string, AnnouncementCategorySlug[]> = {
  hackathons: ["hackathons_competitions"],
  internships: ["internships_placements"],
  "open source": ["career_opportunities"],
  "ai & systems": ["hackathons_competitions", "workshops_events", "career_opportunities"],
  workshops: ["workshops_events"],
  academic: ["academic"],
};

export interface SurfacedNextMove {
  item: AnnouncementItem;
  reason: string;
}

export function getGreetingByHour(hour: number): string {
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

function matchesProfileInterests(item: AnnouncementItem, profile: StudentProfile): boolean {
  const interestLower = profile.interests.map((i) => i.toLowerCase());
  for (const interest of interestLower) {
    const mappedCats = INTEREST_CATEGORY_MAP[interest] ?? [];
    if (mappedCats.includes(item.category)) return true;
    if (item.tags.some((t) => interest.includes(t.toLowerCase()) || t.toLowerCase().includes(interest))) {
      return true;
    }
  }
  if (item.eligibility && item.eligibility.toLowerCase().includes(profile.branch.replace("B.Tech ", "").toLowerCase())) {
    return true;
  }
  return false;
}

export function buildPersonalizedOverview(
  announcements: AnnouncementItem[],
  savedIds: string[],
  profile: StudentProfile
) {
  const relevant = announcements.filter((item) => matchesProfileInterests(item, profile));
  const upcomingRelevant = relevant.filter((item) => Boolean(item.deadlineAt));

  // Prioritize up to 3 actionable items for "Your Next Moves"
  const nextMoves: SurfacedNextMove[] = [];
  const usedIds = new Set<string>();

  for (const item of upcomingRelevant) {
    if (nextMoves.length >= 3) break;
    usedIds.add(item.id);
    const reason =
      item.category === "internships_placements"
        ? `Matches ${profile.branch} · Sem ${profile.semester} · Deadline ${item.deadlineLabel}`
        : item.deadlineLabel
          ? `Deadline approaching (${item.deadlineLabel}) · Matches your interests`
          : "Relevant to your academic profile";
    nextMoves.push({ item, reason });
  }

  for (const item of relevant) {
    if (nextMoves.length >= 3) break;
    if (usedIds.has(item.id)) continue;
    usedIds.add(item.id);
    nextMoves.push({
      item,
      reason: `Matches your interest in ${profile.interests[0] ?? "campus opportunities"}`,
    });
  }

  // Picked for You: curated editorial selection (up to 4)
  const pickedForYou = relevant.slice(0, 4);

  // Recent Campus Activity: compact institutional updates (up to 3)
  const recentCampus = announcements.filter((a) => a.isCampusUpdate).slice(0, 3);

  return {
    relevantCount: relevant.length,
    upcomingDeadlinesCount: upcomingRelevant.length,
    savedCount: savedIds.length,
    nextMoves,
    pickedForYou,
    recentCampus,
  };
}
