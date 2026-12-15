import { ensureCsrfToken } from "./user";
import type { AnnouncementCategorySlug, AnnouncementMediaItem } from "../types/announcement";

export interface ApiPagination {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface ApiAuditLogEntry {
  id: string;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface ApiAdminOverview {
  role: string;
  total_students: number | null;
  pending_approvals: number | null;
  approved_students: number | null;
  suspended_students: number | null;
  unverified_cohort_students: number | null;
  pending_candidates: number;
  published_announcements: number;
  recent_actions: ApiAuditLogEntry[];
}

export interface ApiAdminStudentSummary {
  id: string;
  email: string;
  display_name: string;
  role: string;
  account_status: "pending_approval" | "approved" | "rejected" | "suspended";
  cohort_verified: boolean;
  branch: string | null;
  academic_year: number | null;
  semester: number | null;
  graduation_year: number | null;
  created_at: string;
  approved_at: string | null;
  last_login_at: string | null;
}

export interface ApiAdminStudentDetail extends ApiAdminStudentSummary {
  degree_program: string | null;
  decision_reason: string | null;
  approved_by_user_id: string | null;
}

export interface ApiAdminStudentList {
  items: ApiAdminStudentSummary[];
  pagination: ApiPagination;
}

export interface ApiPasswordRecoveryInit {
  reset_token: string;
  expires_at: string;
  instructions: string;
}

export interface ApiSafeSourceProvenance {
  source_message_id: string;
  sender_email: string;
  subject: string;
  received_at: string;
  extracted_urls: string[];
  source_type: string;
}

export interface ApiCandidateSummary {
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
  confidence: number;
  privacy_flags: string[];
  review_status: string;
  created_at: string;
}

export interface ApiCandidateMediaItem {
  media_asset_id: string;
  url: string;
  original_filename: string | null;
  content_type: string;
  width: number | null;
  height: number | null;
  is_likely_non_content: boolean;
  is_selected: boolean;
  is_primary: boolean;
  display_order: number;
}

export interface ApiAdminAnnouncementMediaResponse {
  selected: AnnouncementMediaItem[];
  available: ApiCandidateMediaItem[];
}

export interface ApiCandidateDetail extends ApiCandidateSummary {
  source: ApiSafeSourceProvenance | null;
  media: ApiCandidateMediaItem[];
}

export interface ApiCandidateList {
  items: ApiCandidateSummary[];
  pagination: ApiPagination;
}

export interface ApiAdminAnnouncement {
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
  mode: string | null;
  eligibility_text: string | null;
  branches: string[];
  years: number[];
  semesters: number[];
  tags: string[];
  visibility: "PUBLIC" | "COHORT" | "PERSONAL";
  publication_status: string;
  published_at: string | null;
  created_at: string;
  updated_at: string;
  media: AnnouncementMediaItem[];
}

export interface ApiAdminAnnouncementList {
  items: ApiAdminAnnouncement[];
  pagination: ApiPagination;
}

export interface ApiAuditLogList {
  items: ApiAuditLogEntry[];
  pagination: ApiPagination;
}

function readCsrfCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(/(?:^|;\s*)motion_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

async function adminRequest<T>(url: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const method = (init.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    const csrf = readCsrfCookie() || (await ensureCsrfToken());
    headers.set("X-CSRF-Token", csrf);
  }
  const res = await fetch(url, { ...init, credentials: "include", headers });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.error?.message) message = body.error.message;
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export function fetchAdminOverview(signal?: AbortSignal): Promise<ApiAdminOverview> {
  return adminRequest<ApiAdminOverview>("/api/v1/admin/overview", { signal });
}

export function fetchAdminStudents(
  params: { q?: string; account_status?: string; sort?: "newest" | "oldest"; page?: number; page_size?: number },
  signal?: AbortSignal
): Promise<ApiAdminStudentList> {
  const sp = new URLSearchParams();
  if (params.q) sp.set("q", params.q);
  if (params.account_status) sp.set("account_status", params.account_status);
  if (params.sort) sp.set("sort", params.sort);
  if (params.page) sp.set("page", String(params.page));
  if (params.page_size) sp.set("page_size", String(params.page_size));
  return adminRequest<ApiAdminStudentList>(`/api/v1/admin/students?${sp.toString()}`, { signal });
}

export function fetchAdminStudentDetail(id: string, signal?: AbortSignal): Promise<ApiAdminStudentDetail> {
  return adminRequest<ApiAdminStudentDetail>(`/api/v1/admin/students/${id}`, { signal });
}

export function approveStudent(id: string, reason?: string): Promise<ApiAdminStudentDetail> {
  return adminRequest<ApiAdminStudentDetail>(`/api/v1/admin/students/${id}/approve`, {
    method: "POST",
    body: JSON.stringify({ reason: reason || null }),
  });
}

export function rejectStudent(id: string, reason?: string): Promise<ApiAdminStudentDetail> {
  return adminRequest<ApiAdminStudentDetail>(`/api/v1/admin/students/${id}/reject`, {
    method: "POST",
    body: JSON.stringify({ reason: reason || null }),
  });
}

export function suspendStudent(id: string, reason?: string): Promise<ApiAdminStudentDetail> {
  return adminRequest<ApiAdminStudentDetail>(`/api/v1/admin/students/${id}/suspend`, {
    method: "POST",
    body: JSON.stringify({ reason: reason || null }),
  });
}

export function reactivateStudent(id: string, reason?: string): Promise<ApiAdminStudentDetail> {
  return adminRequest<ApiAdminStudentDetail>(`/api/v1/admin/students/${id}/reactivate`, {
    method: "POST",
    body: JSON.stringify({ reason: reason || null }),
  });
}

export function verifyStudentCohort(
  id: string,
  payload: {
    degree_program?: string | null;
    branch?: string | null;
    academic_year?: number | null;
    semester?: number | null;
    graduation_year?: number | null;
    cohort_verified: boolean;
    reason?: string | null;
  }
): Promise<ApiAdminStudentDetail> {
  return adminRequest<ApiAdminStudentDetail>(`/api/v1/admin/students/${id}/verify-cohort`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function initiateStudentPasswordReset(id: string): Promise<ApiPasswordRecoveryInit> {
  return adminRequest<ApiPasswordRecoveryInit>(`/api/v1/admin/students/${id}/password-reset`, {
    method: "POST",
  });
}

export function fetchAdminCandidates(
  params: { review_status?: string; category?: string; q?: string; page?: number; page_size?: number },
  signal?: AbortSignal
): Promise<ApiCandidateList> {
  const sp = new URLSearchParams();
  if (params.review_status) sp.set("review_status", params.review_status);
  if (params.category) sp.set("category", params.category);
  if (params.q) sp.set("q", params.q);
  if (params.page) sp.set("page", String(params.page));
  if (params.page_size) sp.set("page_size", String(params.page_size));
  return adminRequest<ApiCandidateList>(`/api/v1/admin/candidates?${sp.toString()}`, { signal });
}

export function fetchAdminCandidateDetail(id: string, signal?: AbortSignal): Promise<ApiCandidateDetail> {
  return adminRequest<ApiCandidateDetail>(`/api/v1/admin/candidates/${id}`, { signal });
}

export function publishCandidate(
  id: string,
  payload: Record<string, unknown>
): Promise<ApiAdminAnnouncement> {
  return adminRequest<ApiAdminAnnouncement>(`/api/v1/admin/candidates/${id}/publish`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function rejectCandidate(id: string, reason?: string): Promise<ApiCandidateSummary> {
  return adminRequest<ApiCandidateSummary>(`/api/v1/admin/candidates/${id}/reject`, {
    method: "POST",
    body: JSON.stringify({ reason: reason || null }),
  });
}

export function reEvaluateCandidate(id: string): Promise<ApiCandidateDetail> {
  return adminRequest<ApiCandidateDetail>(`/api/v1/admin/candidates/${id}/re-evaluate`, {
    method: "POST",
  });
}

export function fetchAdminAnnouncements(
  params: { publication_status?: string; category?: string; visibility?: string; q?: string; page?: number; page_size?: number },
  signal?: AbortSignal
): Promise<ApiAdminAnnouncementList> {
  const sp = new URLSearchParams();
  if (params.publication_status) sp.set("publication_status", params.publication_status);
  if (params.category) sp.set("category", params.category);
  if (params.visibility) sp.set("visibility", params.visibility);
  if (params.q) sp.set("q", params.q);
  if (params.page) sp.set("page", String(params.page));
  if (params.page_size) sp.set("page_size", String(params.page_size));
  return adminRequest<ApiAdminAnnouncementList>(`/api/v1/admin/announcements?${sp.toString()}`, { signal });
}

export function updateAdminAnnouncement(
  id: string,
  payload: Record<string, unknown>
): Promise<ApiAdminAnnouncement> {
  return adminRequest<ApiAdminAnnouncement>(`/api/v1/admin/announcements/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function unpublishAdminAnnouncement(id: string, reason?: string): Promise<ApiAdminAnnouncement> {
  return adminRequest<ApiAdminAnnouncement>(`/api/v1/admin/announcements/${id}/unpublish`, {
    method: "POST",
    body: JSON.stringify({ reason: reason || null }),
  });
}

export function updateCandidateMedia(
  id: string,
  selectedMediaIds: string[],
  primaryMediaId: string | null
): Promise<ApiCandidateMediaItem[]> {
  return adminRequest<ApiCandidateMediaItem[]>(`/api/v1/admin/candidates/${id}/media`, {
    method: "PUT",
    body: JSON.stringify({
      selected_media_ids: selectedMediaIds,
      primary_media_id: primaryMediaId,
    }),
  });
}

export function fetchAdminAnnouncementMedia(id: string): Promise<ApiAdminAnnouncementMediaResponse> {
  return adminRequest<ApiAdminAnnouncementMediaResponse>(`/api/v1/admin/announcements/${id}/media`);
}

export function updateAdminAnnouncementMedia(
  id: string,
  selectedMediaIds: string[],
  primaryMediaId: string | null
): Promise<ApiAdminAnnouncementMediaResponse> {
  return adminRequest<ApiAdminAnnouncementMediaResponse>(`/api/v1/admin/announcements/${id}/media`, {
    method: "PUT",
    body: JSON.stringify({
      selected_media_ids: selectedMediaIds,
      primary_media_id: primaryMediaId,
    }),
  });
}

export function fetchAdminAuditLogs(
  params: { resource_id?: string; page?: number; page_size?: number },
  signal?: AbortSignal
): Promise<ApiAuditLogList> {
  const sp = new URLSearchParams();
  if (params.resource_id) sp.set("resource_id", params.resource_id);
  if (params.page) sp.set("page", String(params.page));
  if (params.page_size) sp.set("page_size", String(params.page_size));
  return adminRequest<ApiAuditLogList>(`/api/v1/admin/audit-logs?${sp.toString()}`, { signal });
}

export interface ApiImportFileResult {
  filename: string;
  status: string;
  detail: string | null;
  source_message_id: string | null;
}

export interface ApiImportBatch {
  id: string;
  source_type: string;
  status: string;
  submitted_count: number;
  accepted_count: number;
  duplicate_count: number;
  filtered_count: number;
  processed_count: number;
  failed_count: number;
  candidates_created_count: number;
  file_results: ApiImportFileResult[];
  created_at: string;
  completed_at: string | null;
}

export interface ApiGraphConfigStatus {
  configured: boolean;
  mock_mode: boolean;
  has_connection: boolean;
}

export interface ApiMailConnectionSummary {
  id: string;
  provider: string;
  mailbox_email: string;
  status: string;
  last_synced_at: string | null;
  last_sync_status: string;
  messages_fetched_count: number;
}

export async function uploadImportBatch(files: File[]): Promise<ApiImportBatch> {
  const csrf = readCsrfCookie() || (await ensureCsrfToken());
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  const res = await fetch("/api/v1/admin/imports", {
    method: "POST",
    credentials: "include",
    headers: { Accept: "application/json", "X-CSRF-Token": csrf },
    body: formData,
  });
  if (!res.ok) {
    let message = `Import failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.error?.message) message = body.error.message;
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return (await res.json()) as ApiImportBatch;
}

export interface ApiMediaEnrichFileResult {
  filename: string;
  status: string;
  images_added: number;
  detail: string | null;
}

export interface ApiMediaEnrichResponse {
  submitted_count: number;
  enriched_count: number;
  results: ApiMediaEnrichFileResult[];
}

export async function enrichImportMedia(files: File[]): Promise<ApiMediaEnrichResponse> {
  const csrf = readCsrfCookie() || (await ensureCsrfToken());
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  const res = await fetch("/api/v1/admin/imports/enrich-media", {
    method: "POST",
    credentials: "include",
    headers: { Accept: "application/json", "X-CSRF-Token": csrf },
    body: formData,
  });
  if (!res.ok) {
    let message = `Media enrichment failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.error?.message) message = body.error.message;
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return (await res.json()) as ApiMediaEnrichResponse;
}

export function fetchImportBatches(signal?: AbortSignal): Promise<ApiImportBatch[]> {
  return adminRequest<ApiImportBatch[]>("/api/v1/admin/imports", { signal });
}

export function fetchImportBatch(batchId: string, signal?: AbortSignal): Promise<ApiImportBatch> {
  return adminRequest<ApiImportBatch>(`/api/v1/admin/imports/${batchId}`, { signal });
}

export function retryImportBatch(batchId: string): Promise<ApiImportBatch> {
  return adminRequest<ApiImportBatch>(`/api/v1/admin/imports/${batchId}/retry`, { method: "POST" });
}

export function fetchGraphStatus(signal?: AbortSignal): Promise<ApiGraphConfigStatus> {
  return adminRequest<ApiGraphConfigStatus>("/api/v1/mail-connections/status", { signal });
}

export function fetchMailConnections(signal?: AbortSignal): Promise<ApiMailConnectionSummary[]> {
  return adminRequest<ApiMailConnectionSummary[]>("/api/v1/mail-connections", { signal });
}

export function triggerMailSync(connectionId: string): Promise<unknown> {
  return adminRequest(`/api/v1/mail-connections/${connectionId}/sync`, { method: "POST" });
}

export function disconnectMailConnection(connectionId: string): Promise<unknown> {
  return adminRequest(`/api/v1/mail-connections/${connectionId}/disconnect`, { method: "POST" });
}
