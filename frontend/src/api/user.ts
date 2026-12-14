import { mapApiAnnouncement, type ApiAnnouncementSummary } from "./announcements";
import type { AnnouncementCategorySlug, AnnouncementItem } from "../types/announcement";

export type AccountStatus = "pending_approval" | "approved" | "rejected" | "suspended";

export interface ApiCurrentUser {
  id: string;
  email: string;
  display_name: string;
  role: string;
  account_status: AccountStatus;
  institution_id: string;
  csrf_token: string | null;
  has_connected_mailbox: boolean;
}

export interface ApiRegisterPayload {
  full_name: string;
  email: string;
  institution_slug: string;
  password: string;
}

export interface ApiRegisterResponse {
  status: string;
  message: string;
}

export interface ApiLoginPayload {
  email: string;
  password: string;
}

export interface ApiProfile {
  full_name: string;
  institution_name: string;
  degree_program: string | null;
  branch: string | null;
  academic_year: number | null;
  semester: number | null;
  graduation_year: number | null;
  skills: string[];
  career_goals: string | null;
  updated_at: string | null;
}

export interface ApiProfileUpdate {
  full_name?: string;
  degree_program?: string | null;
  branch?: string | null;
  academic_year?: number | null;
  semester?: number | null;
  graduation_year?: number | null;
  skills?: string[];
  career_goals?: string | null;
}

export interface ApiPreferences {
  preferred_categories: AnnouncementCategorySlug[];
  opportunity_interests: string[];
  technology_interests: string[];
  career_domains: string[];
  learning_interests: string[];
}

export interface ApiBookmarkItem {
  announcement_id: string;
  created_at: string;
  announcement: ApiAnnouncementSummary;
}

export interface ApiBookmarkListResponse {
  items: ApiBookmarkItem[];
  total: number;
}

let memoryCsrfToken: string | null = null;

function getCsrfCookie(): string | null {
  if (typeof document === "undefined") return memoryCsrfToken;
  const match = document.cookie.match(/(?:^|;\s*)motion_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : memoryCsrfToken;
}

export async function ensureCsrfToken(): Promise<string> {
  const existing = getCsrfCookie();
  if (existing) return existing;
  const res = await fetch("/api/v1/auth/csrf", {
    credentials: "include",
    headers: { Accept: "application/json" },
  });
  if (!res.ok) {
    throw new Error("Failed to initialize security token.");
  }
  const data = (await res.json()) as { csrf_token: string };
  memoryCsrfToken = data.csrf_token;
  return data.csrf_token;
}

async function apiRequest<T>(url: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const method = (init.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    const csrf = getCsrfCookie() || (await ensureCsrfToken());
    if (csrf) {
      headers.set("X-CSRF-Token", csrf);
    }
  }

  const res = await fetch(url, {
    ...init,
    credentials: "include",
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.error?.message) {
        message = errBody.error.message;
      }
    } catch {
      // Ignore parse error
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export async function fetchAuthMe(signal?: AbortSignal): Promise<ApiCurrentUser | null> {
  try {
    const res = await fetch("/api/v1/auth/me", {
      credentials: "include",
      headers: { Accept: "application/json" },
      signal,
    });
    if (res.status === 401 || !res.ok) return null;
    const data = (await res.json()) as ApiCurrentUser;
    if (data.csrf_token) {
      memoryCsrfToken = data.csrf_token;
    }
    return data;
  } catch {
    return null;
  }
}

export async function registerStudent(payload: ApiRegisterPayload): Promise<ApiRegisterResponse> {
  await ensureCsrfToken();
  return apiRequest<ApiRegisterResponse>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function loginStudent(payload: ApiLoginPayload): Promise<ApiCurrentUser> {
  await ensureCsrfToken();
  const user = await apiRequest<ApiCurrentUser>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  if (user.csrf_token) {
    memoryCsrfToken = user.csrf_token;
  }
  return user;
}

export async function logoutStudent(): Promise<void> {
  await apiRequest<{ status: string }>("/api/v1/auth/logout", {
    method: "POST",
  });
  memoryCsrfToken = null;
}

export async function confirmPasswordReset(token: string, newPassword: string): Promise<void> {
  await ensureCsrfToken();
  await apiRequest<{ status: string }>("/api/v1/auth/password-reset/confirm", {
    method: "POST",
    body: JSON.stringify({ token, new_password: newPassword }),
  });
}

export async function fetchProfile(signal?: AbortSignal): Promise<ApiProfile> {
  return apiRequest<ApiProfile>("/api/v1/profile", { signal });
}

export async function updateProfile(payload: ApiProfileUpdate): Promise<ApiProfile> {
  return apiRequest<ApiProfile>("/api/v1/profile", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function fetchPreferences(signal?: AbortSignal): Promise<ApiPreferences> {
  return apiRequest<ApiPreferences>("/api/v1/preferences", { signal });
}

export async function updatePreferences(payload: ApiPreferences): Promise<ApiPreferences> {
  return apiRequest<ApiPreferences>("/api/v1/preferences", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function fetchBookmarks(signal?: AbortSignal): Promise<AnnouncementItem[]> {
  const data = await apiRequest<ApiBookmarkListResponse>("/api/v1/bookmarks", { signal });
  return data.items.map((item) => mapApiAnnouncement(item.announcement));
}

export async function addBookmark(announcementId: string): Promise<AnnouncementItem> {
  const data = await apiRequest<ApiBookmarkItem>(`/api/v1/bookmarks/${announcementId}`, {
    method: "POST",
  });
  return mapApiAnnouncement(data.announcement);
}

export async function removeBookmark(announcementId: string): Promise<void> {
  await apiRequest<{ status: string }>(`/api/v1/bookmarks/${announcementId}`, {
    method: "DELETE",
  });
}
