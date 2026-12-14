from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AdminDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)


class CohortVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    degree_program: str | None = Field(default=None, max_length=100)
    branch: str | None = Field(default=None, max_length=100)
    academic_year: int | None = Field(default=None, ge=1, le=6)
    semester: int | None = Field(default=None, ge=1, le=12)
    graduation_year: int | None = Field(default=None, ge=2020, le=2035)
    cohort_verified: bool = True
    reason: str | None = Field(default=None, max_length=500)


class AdminStudentSummary(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    account_status: str
    cohort_verified: bool
    branch: str | None
    academic_year: int | None
    semester: int | None
    graduation_year: int | None
    created_at: datetime
    approved_at: datetime | None
    last_login_at: datetime | None


class AdminStudentDetail(AdminStudentSummary):
    degree_program: str | None
    decision_reason: str | None
    approved_by_user_id: str | None


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_next: bool
    has_prev: bool


class AdminStudentListResponse(BaseModel):
    items: list[AdminStudentSummary]
    pagination: PaginationMeta


class PasswordRecoveryInitResponse(BaseModel):
    reset_token: str
    expires_at: datetime
    instructions: str


class AuditLogEntryResponse(BaseModel):
    id: str
    actor_user_id: str | None
    action: str
    resource_type: str
    resource_id: str | None
    metadata_json: dict
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogEntryResponse]
    pagination: PaginationMeta


class AdminOverviewResponse(BaseModel):
    role: str
    total_students: int | None = None
    pending_approvals: int | None = None
    approved_students: int | None = None
    suspended_students: int | None = None
    unverified_cohort_students: int | None = None
    pending_candidates: int
    published_announcements: int
    recent_actions: list[AuditLogEntryResponse]
