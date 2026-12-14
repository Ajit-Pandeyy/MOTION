import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.admin.schemas import (
    AdminDecisionRequest,
    AdminOverviewResponse,
    AdminStudentDetail,
    AdminStudentListResponse,
    AuditLogListResponse,
    CohortVerifyRequest,
    PasswordRecoveryInitResponse,
)
from app.modules.admin.service import AdminStudentService
from app.modules.authentication.dependencies import require_csrf, require_roles
from app.modules.users_institutions.models import User

router = APIRouter(prefix="/admin", tags=["admin"])
_service = AdminStudentService()


@router.get("/overview", response_model=AdminOverviewResponse)
def get_admin_overview(
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> AdminOverviewResponse:
    return _service.get_overview(db, actor)


@router.get("/students", response_model=AdminStudentListResponse)
def list_students(
    q: str | None = Query(default=None, max_length=200),
    account_status: Literal["pending_approval", "approved", "rejected", "suspended"] | None = Query(default=None),
    sort: Literal["newest", "oldest"] = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AdminStudentListResponse:
    return _service.list_students(
        db,
        admin,
        q=q,
        account_status=account_status,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/students/{student_id}", response_model=AdminStudentDetail)
def get_student(
    student_id: uuid.UUID,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AdminStudentDetail:
    return _service.get_student(db, admin, student_id)


@router.post("/students/{student_id}/approve", response_model=AdminStudentDetail, dependencies=[Depends(require_csrf)])
def approve_student(
    student_id: uuid.UUID,
    payload: AdminDecisionRequest | None = None,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AdminStudentDetail:
    return _service.approve_student(db, admin, student_id, payload.reason if payload else None)


@router.post("/students/{student_id}/reject", response_model=AdminStudentDetail, dependencies=[Depends(require_csrf)])
def reject_student(
    student_id: uuid.UUID,
    payload: AdminDecisionRequest | None = None,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AdminStudentDetail:
    return _service.reject_student(db, admin, student_id, payload.reason if payload else None)


@router.post("/students/{student_id}/suspend", response_model=AdminStudentDetail, dependencies=[Depends(require_csrf)])
def suspend_student(
    student_id: uuid.UUID,
    payload: AdminDecisionRequest | None = None,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AdminStudentDetail:
    return _service.suspend_student(db, admin, student_id, payload.reason if payload else None)


@router.post(
    "/students/{student_id}/reactivate",
    response_model=AdminStudentDetail,
    dependencies=[Depends(require_csrf)],
)
def reactivate_student(
    student_id: uuid.UUID,
    payload: AdminDecisionRequest | None = None,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AdminStudentDetail:
    return _service.reactivate_student(db, admin, student_id, payload.reason if payload else None)


@router.post(
    "/students/{student_id}/verify-cohort",
    response_model=AdminStudentDetail,
    dependencies=[Depends(require_csrf)],
)
def verify_student_cohort(
    student_id: uuid.UUID,
    payload: CohortVerifyRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AdminStudentDetail:
    return _service.verify_cohort(db, admin, student_id, payload)


@router.post(
    "/students/{student_id}/password-reset",
    response_model=PasswordRecoveryInitResponse,
    dependencies=[Depends(require_csrf)],
)
def initiate_student_password_reset(
    student_id: uuid.UUID,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> PasswordRecoveryInitResponse:
    return _service.initiate_password_recovery(db, admin, student_id)


@router.get("/audit-logs", response_model=AuditLogListResponse)
def list_audit_logs(
    resource_id: str | None = Query(default=None, max_length=128),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    return _service.list_audit_logs(db, admin, resource_id=resource_id, page=page, page_size=page_size)
