import {
  mapApiAnnouncement,
  type ApiAnnouncementSummary,
  type ApiPaginationMeta,
} from "./announcements";
import type { AnnouncementItem } from "../types/announcement";

export interface ApiRecommendationItem {
  announcement: ApiAnnouncementSummary;
  relevance_score: number;
  reasons: string[];
  matched_criteria: string[];
}

export interface ApiRecommendationListResponse {
  items: ApiRecommendationItem[];
  pagination: ApiPaginationMeta;
}

export interface ApiNextMove {
  announcement: ApiAnnouncementSummary;
  action_label: string;
  reason: string;
  relevance_score: number;
}

export interface RecommendationEntry {
  item: AnnouncementItem;
  score: number;
  reasons: string[];
  matchedCriteria: string[];
}

export interface NextMoveEntry {
  item: AnnouncementItem;
  actionLabel: string;
  reason: string;
  score: number;
}

export async function fetchRecommendationsFeed(
  params: { page?: number; pageSize?: number; category?: string; q?: string } = {},
  signal?: AbortSignal
): Promise<{ items: RecommendationEntry[]; pagination: ApiPaginationMeta }> {
  const sp = new URLSearchParams();
  sp.set("page", String(params.page ?? 1));
  sp.set("page_size", String(params.pageSize ?? 20));
  if (params.category) sp.set("category", params.category);
  if (params.q && params.q.trim()) sp.set("q", params.q.trim());

  const res = await fetch(`/api/v1/recommendations?${sp.toString()}`, {
    credentials: "include",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) {
    throw new Error(`Failed to load recommendations (${res.status})`);
  }
  const data = (await res.json()) as ApiRecommendationListResponse;
  return {
    items: data.items.map((entry) => ({
      item: mapApiAnnouncement(entry.announcement),
      score: entry.relevance_score,
      reasons: entry.reasons,
      matchedCriteria: entry.matched_criteria,
    })),
    pagination: data.pagination,
  };
}

export async function fetchRecommendations(
  pageSize = 6,
  signal?: AbortSignal
): Promise<{ items: RecommendationEntry[]; pagination: ApiPaginationMeta }> {
  return fetchRecommendationsFeed({ page: 1, pageSize }, signal);
}

export async function fetchNextMoves(
  limit = 3,
  signal?: AbortSignal
): Promise<NextMoveEntry[]> {
  const res = await fetch(`/api/v1/recommendations/next-moves?limit=${limit}`, {
    credentials: "include",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) {
    throw new Error(`Failed to load next moves (${res.status})`);
  }
  const data = (await res.json()) as ApiNextMove[];
  return data.map((entry) => ({
    item: mapApiAnnouncement(entry.announcement),
    actionLabel: entry.action_label,
    reason: entry.reason,
    score: entry.relevance_score,
  }));
}
