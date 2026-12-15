import type { AnnouncementCategorySlug, AnnouncementItem, AnnouncementMediaItem } from "../types/announcement";

export interface ApiPaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface ApiAnnouncementSummary {
  id: string;
  title: string;
  description: string | null;
  organizer: string | null;
  category: AnnouncementCategorySlug;
  subcategory: string | null;
  registration_url: string | null;
  start_at: string | null;
  end_at: string | null;
  deadline_at: string | null;
  timing_raw_text: string | null;
  location: string | null;
  mode: "online" | "offline" | "hybrid" | null;
  eligibility_text: string | null;
  branches: string[];
  years: number[];
  semesters: number[];
  tags: string[];
  visibility: string;
  published_at: string | null;
  media?: AnnouncementMediaItem[];
}

export interface ApiAnnouncementDetail extends ApiAnnouncementSummary {
  created_at: string;
  updated_at: string;
}

export interface ApiAnnouncementListResponse {
  items: ApiAnnouncementSummary[];
  pagination: ApiPaginationMeta;
}

export interface ApiCategoryCount {
  category: string;
  count: number;
}

export interface AnnouncementQueryParams {
  q?: string;
  category?: string;
  subcategory?: string;
  branch?: string;
  year?: number;
  semester?: number;
  upcoming_only?: boolean;
  sort?: "newest" | "deadline_asc";
  page?: number;
  page_size?: number;
}

function formatShortDate(iso: string | null): string | undefined {
  if (!iso) return undefined;
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return undefined;
  return dt.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function mapApiAnnouncement(api: ApiAnnouncementSummary): AnnouncementItem {
  const pubDate = api.published_at ? api.published_at.slice(0, 10) : "Recent";
  const deadlineLabel = formatShortDate(api.deadline_at);

  return {
    id: api.id,
    title: api.title,
    description: api.description ?? "",
    category: api.category,
    subcategory: api.subcategory ?? undefined,
    organizer: api.organizer ?? "College Notice",
    publishedAt: pubDate,
    deadlineAt: api.deadline_at ?? undefined,
    deadlineLabel,
    eligibility: api.eligibility_text ?? undefined,
    mode: api.mode ?? undefined,
    venue: api.location ?? undefined,
    registrationUrl: api.registration_url ?? undefined,
    tags: api.tags ?? [],
    media: api.media ?? [],
    isForYou: true,
    isCampusUpdate:
      api.category === "academic" ||
      api.category === "notices_administration" ||
      api.category === "student_achievements",
    isMock: false,
  };
}

async function requestJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, {
    credentials: "include",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!response.ok) {
    let message =
      response.status >= 500
        ? "Backend API is unreachable. Make sure FastAPI is running on port 8000."
        : `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (errBody?.error?.message) {
        message = errBody.error.message;
      }
    } catch {
      // Ignore JSON parse errors on proxy/plain-text error bodies
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export async function fetchAnnouncements(
  params: AnnouncementQueryParams = {},
  signal?: AbortSignal
): Promise<{ items: AnnouncementItem[]; pagination: ApiPaginationMeta }> {
  const search = new URLSearchParams();
  if (params.q) search.set("q", params.q);
  if (params.category) search.set("category", params.category);
  if (params.subcategory) search.set("subcategory", params.subcategory);
  if (params.branch) search.set("branch", params.branch);
  if (params.year !== undefined) search.set("year", String(params.year));
  if (params.semester !== undefined) search.set("semester", String(params.semester));
  if (params.upcoming_only) search.set("upcoming_only", "true");
  if (params.sort) search.set("sort", params.sort);
  if (params.page !== undefined) search.set("page", String(params.page));
  if (params.page_size !== undefined) search.set("page_size", String(params.page_size));

  const qs = search.toString();
  const data = await requestJson<ApiAnnouncementListResponse>(
    `/api/v1/announcements${qs ? `?${qs}` : ""}`,
    signal
  );
  return {
    items: data.items.map(mapApiAnnouncement),
    pagination: data.pagination,
  };
}

export async function fetchAnnouncementDetail(
  id: string,
  signal?: AbortSignal
): Promise<AnnouncementItem> {
  const data = await requestJson<ApiAnnouncementDetail>(`/api/v1/announcements/${id}`, signal);
  return mapApiAnnouncement(data);
}

export async function fetchUpcomingAnnouncements(
  limit = 10,
  signal?: AbortSignal
): Promise<AnnouncementItem[]> {
  const data = await requestJson<ApiAnnouncementSummary[]>(
    `/api/v1/announcements/upcoming?limit=${limit}`,
    signal
  );
  return data.map(mapApiAnnouncement);
}

export async function fetchAnnouncementCategories(
  signal?: AbortSignal
): Promise<ApiCategoryCount[]> {
  return requestJson<ApiCategoryCount[]>("/api/v1/announcements/categories", signal);
}
