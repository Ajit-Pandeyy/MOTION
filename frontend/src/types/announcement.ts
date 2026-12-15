export type AnnouncementCategorySlug =
  | "student_achievements"
  | "hackathons_competitions"
  | "internships_placements"
  | "career_opportunities"
  | "workshops_events"
  | "academic"
  | "notices_administration"
  | "miscellaneous";

export interface AnnouncementMediaItem {
  id: string;
  media_asset_id: string;
  url: string;
  content_type: string;
  width: number | null;
  height: number | null;
  is_primary: boolean;
  display_order: number;
}

export interface AnnouncementItem {
  id: string;
  title: string;
  description: string;
  category: AnnouncementCategorySlug;
  subcategory?: string;
  organizer: string;
  publishedAt: string;
  deadlineAt?: string;
  deadlineLabel?: string;
  eligibility?: string;
  mode?: "online" | "offline" | "hybrid";
  venue?: string;
  registrationUrl?: string;
  tags: string[];
  media?: AnnouncementMediaItem[];
  isForYou?: boolean;
  isCampusUpdate?: boolean;
  isMock?: boolean;
}

export const CATEGORY_META: Record<
  AnnouncementCategorySlug,
  { label: string; shortLabel: string; routeSlug: string }
> = {
  student_achievements: {
    label: "Student Achievements",
    shortLabel: "Achievements",
    routeSlug: "achievements",
  },
  hackathons_competitions: {
    label: "Hackathons & Competitions",
    shortLabel: "Hackathons",
    routeSlug: "hackathons",
  },
  internships_placements: {
    label: "Internships & Placements",
    shortLabel: "Internships",
    routeSlug: "internships",
  },
  career_opportunities: {
    label: "Career & Opportunities",
    shortLabel: "Opportunities",
    routeSlug: "opportunities",
  },
  workshops_events: {
    label: "Workshops & Events",
    shortLabel: "Workshops",
    routeSlug: "workshops",
  },
  academic: {
    label: "Academic",
    shortLabel: "Academic",
    routeSlug: "academic",
  },
  notices_administration: {
    label: "Notices & Administration",
    shortLabel: "Notices",
    routeSlug: "notices",
  },
  miscellaneous: {
    label: "Miscellaneous",
    shortLabel: "Misc",
    routeSlug: "miscellaneous",
  },
};
