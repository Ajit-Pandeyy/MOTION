import hashlib
import math
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import AuthorizationError, MotionError, NotFoundError
from app.modules.admin.schemas import (
    AdminOverviewResponse,
    AdminStudentDetail,
    AdminStudentListResponse,
    AdminStudentSummary,
    AuditLogEntryResponse,
    AuditLogListResponse,
    CohortVerifyRequest,
    PaginationMeta,
    PasswordRecoveryInitResponse,
)
from app.modules.announcements_moderation.models import Announcement
from app.modules.background_jobs.models import AuditLog
from app.modules.classification_extraction.models import AnnouncementCandidate
from app.modules.users_institutions.models import PasswordResetToken, User, UserProfile


class AdminStudentService:
    """Administrator-controlled student lifecycle, cohort verification, recovery, and audit service."""

    def get_overview(self, db: Session, actor: User) -> AdminOverviewResponse:
        pending_candidates = int(
            db.scalar(
                select(func.count(AnnouncementCandidate.id)).where(
                    AnnouncementCandidate.institution_id == actor.institution_id,
                    AnnouncementCandidate.review_status == "pending",
                )
            )
            or 0
        )
        published_announcements = int(
            db.scalar(
                select(func.count(Announcement.id)).where(
                    Announcement.institution_id == actor.institution_id,
                    Announcement.publication_status == "published",
                )
            )
            or 0
        )

        if actor.role == "moderator":
            recent_stmt = (
                select(AuditLog)
                .where(
                    AuditLog.institution_id == actor.institution_id,
                    AuditLog.resource_type.in_(["announcement", "announcement_candidate"]),
                )
                .order_by(AuditLog.created_at.desc())
                .limit(10)
            )
            recent_rows = list(db.scalars(recent_stmt).all())
            return AdminOverviewResponse(
                role=actor.role,
                pending_candidates=pending_candidates,
                published_announcements=published_announcements,
                recent_actions=[
                    AuditLogEntryResponse(
                        id=str(r.id),
                        actor_user_id=str(r.actor_user_id) if r.actor_user_id else None,
                        action=r.action,
                        resource_type=r.resource_type,
                        resource_id=r.resource_id,
                        metadata_json=dict(r.metadata_json or {}),
                        created_at=r.created_at,
                    )
                    for r in recent_rows
                ],
            )

        students = list(
            db.scalars(
                select(User).where(User.institution_id == actor.institution_id, User.role == "student")
            ).all()
        )
        student_ids = [s.id for s in students]
        unverified = 0
        if student_ids:
            profiles = list(db.scalars(select(UserProfile).where(UserProfile.user_id.in_(student_ids))).all())
            unverified = sum(1 for p in profiles if not p.cohort_verified)

        recent_rows = list(
            db.scalars(
                select(AuditLog)
                .where(AuditLog.institution_id == actor.institution_id)
                .order_by(AuditLog.created_at.desc())
                .limit(10)
            ).all()
        )
        return AdminOverviewResponse(
            role=actor.role,
            total_students=len(students),
            pending_approvals=sum(1 for s in students if s.account_status == "pending_approval"),
            approved_students=sum(1 for s in students if s.account_status == "approved"),
            suspended_students=sum(1 for s in students if s.account_status == "suspended"),
            unverified_cohort_students=unverified,
            pending_candidates=pending_candidates,
            published_announcements=published_announcements,
            recent_actions=[
                AuditLogEntryResponse(
                    id=str(r.id),
                    actor_user_id=str(r.actor_user_id) if r.actor_user_id else None,
                    action=r.action,
                    resource_type=r.resource_type,
                    resource_id=r.resource_id,
                    metadata_json=dict(r.metadata_json or {}),
                    created_at=r.created_at,
                )
                for r in recent_rows
            ],
        )

    def _get_student_and_profile(
        self,
        db: Session,
        admin: User,
        student_id: uuid.UUID,
    ) -> tuple[User, UserProfile | None]:
        target = db.get(User, student_id)
        if target is None or target.institution_id != admin.institution_id:
            raise NotFoundError("Student account not found.")
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == target.id))
        return target, profile

    def _to_summary(self, u: User, p: UserProfile | None) -> AdminStudentSummary:
        return AdminStudentSummary(
            id=str(u.id),
            email=u.email,
            display_name=u.display_name,
            role=u.role,
            account_status=u.account_status,
            cohort_verified=bool(p.cohort_verified) if p else False,
            branch=p.branch if p else None,
            academic_year=p.academic_year if p else None,
            semester=p.semester if p else None,
            graduation_year=p.graduation_year if p else None,
            created_at=u.created_at,
            approved_at=u.approved_at,
            last_login_at=u.last_login_at,
        )

    def _to_detail(self, u: User, p: UserProfile | None) -> AdminStudentDetail:
        base = self._to_summary(u, p)
        return AdminStudentDetail(
            **base.model_dump(),
            degree_program=p.degree_program if p else None,
            decision_reason=u.decision_reason,
            approved_by_user_id=str(u.approved_by_user_id) if u.approved_by_user_id else None,
        )

    def list_students(
        self,
        db: Session,
        admin: User,
        *,
        q: str | None = None,
        account_status: str | None = None,
        sort: str = "newest",
        page: int = 1,
        page_size: int = 20,
    ) -> AdminStudentListResponse:
        stmt = select(User).where(
            User.institution_id == admin.institution_id,
            User.role == "student",
        )
        if account_status:
            stmt = stmt.where(User.account_status == account_status)
        if q and q.strip():
            term = f"%{q.strip()}%"
            stmt = stmt.where(or_(User.display_name.ilike(term), User.email.ilike(term)))

        stmt = stmt.order_by(User.created_at.asc() if sort == "oldest" else User.created_at.desc())
        all_users = list(db.scalars(stmt).all())
        total_items = len(all_users)
        total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1
        start = (page - 1) * page_size
        page_users = all_users[start : start + page_size]

        profiles_by_uid = {}
        if page_users:
            uids = [u.id for u in page_users]
            profiles = db.scalars(select(UserProfile).where(UserProfile.user_id.in_(uids))).all()
            profiles_by_uid = {p.user_id: p for p in profiles}

        return AdminStudentListResponse(
            items=[self._to_summary(u, profiles_by_uid.get(u.id)) for u in page_users],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total_items,
                total_pages=total_pages,
                has_next=page < total_pages and total_items > 0,
                has_prev=page > 1,
            ),
        )

    def get_student(self, db: Session, admin: User, student_id: uuid.UUID) -> AdminStudentDetail:
        target, profile = self._get_student_and_profile(db, admin, student_id)
        if target.role != "student":
            raise NotFoundError("Student account not found.")
        return self._to_detail(target, profile)

    def _transition_status(
        self,
        db: Session,
        admin: User,
        student_id: uuid.UUID,
        *,
        allowed_from: tuple[str, ...],
        new_status: str,
        action: str,
        reason: str | None = None,
        bump_session: bool = False,
        set_approved: bool = False,
    ) -> AdminStudentDetail:
        target, _ = self._get_student_and_profile(db, admin, student_id)
        if target.id == admin.id:
            raise AuthorizationError(
                "Administrators cannot modify their own account status.",
                code="self_action_forbidden",
            )
        if target.role != "student":
            raise AuthorizationError("This endpoint manages student accounts only.", code="forbidden_role")

        prev_status = target.account_status
        if prev_status not in allowed_from:
            raise MotionError(
                f"Cannot transition account from '{prev_status}' to '{new_status}'.",
                code="invalid_state_transition",
                status_code=409,
            )

        now = datetime.now(UTC)
        values: dict = {
            "account_status": new_status,
            "decision_reason": reason.strip() if reason else None,
        }
        if set_approved:
            values["approved_at"] = now
            values["approved_by_user_id"] = admin.id
        if bump_session:
            values["session_version"] = User.session_version + 1

        # Concurrency-safe conditional update
        res = db.execute(
            update(User)
            .where(
                User.id == target.id,
                User.institution_id == admin.institution_id,
                User.account_status.in_(allowed_from),
            )
            .values(**values)
        )
        if res.rowcount != 1:
            db.rollback()
            raise MotionError(
                "Account status changed concurrently; please refresh and retry.",
                code="concurrent_state_conflict",
                status_code=409,
            )

        db.add(
            AuditLog(
                institution_id=admin.institution_id,
                actor_user_id=admin.id,
                action=action,
                resource_type="user",
                resource_id=str(target.id),
                metadata_json={
                    "previous_status": prev_status,
                    "new_status": new_status,
                    "reason": reason.strip() if reason else None,
                },
            )
        )
        db.commit()
        db.expire_all()
        updated, profile = self._get_student_and_profile(db, admin, student_id)
        return self._to_detail(updated, profile)

    def approve_student(
        self, db: Session, admin: User, student_id: uuid.UUID, reason: str | None
    ) -> AdminStudentDetail:
        return self._transition_status(
            db,
            admin,
            student_id,
            allowed_from=("pending_approval", "rejected"),
            new_status="approved",
            action="student_approved",
            reason=reason,
            set_approved=True,
        )

    def reject_student(self, db: Session, admin: User, student_id: uuid.UUID, reason: str | None) -> AdminStudentDetail:
        return self._transition_status(
            db,
            admin,
            student_id,
            allowed_from=("pending_approval",),
            new_status="rejected",
            action="student_rejected",
            reason=reason,
        )

    def suspend_student(
        self, db: Session, admin: User, student_id: uuid.UUID, reason: str | None
    ) -> AdminStudentDetail:
        return self._transition_status(
            db,
            admin,
            student_id,
            allowed_from=("approved", "pending_approval"),
            new_status="suspended",
            action="student_suspended",
            reason=reason,
            bump_session=True,
        )

    def reactivate_student(
        self, db: Session, admin: User, student_id: uuid.UUID, reason: str | None
    ) -> AdminStudentDetail:
        target, _ = self._get_student_and_profile(db, admin, student_id)
        # Preserve prior approval state: a pending account suspended before approval must return to pending_approval
        target_status = "approved" if target.approved_at is not None else "pending_approval"
        return self._transition_status(
            db,
            admin,
            student_id,
            allowed_from=("suspended",),
            new_status=target_status,
            action="student_reactivated",
            reason=reason,
            set_approved=(target_status == "approved"),
        )

    def verify_cohort(
        self,
        db: Session,
        admin: User,
        student_id: uuid.UUID,
        payload: CohortVerifyRequest,
    ) -> AdminStudentDetail:
        target, profile = self._get_student_and_profile(db, admin, student_id)
        if target.role != "student":
            raise AuthorizationError("Cohort verification applies to student accounts only.", code="forbidden_role")
        if profile is None:
            profile = UserProfile(
                user_id=target.id,
                interests_json=[],
                skills_json=[],
                preferences_json={},
                cohort_verified=False,
                digest_enabled=False,
            )
            db.add(profile)
            db.flush()

        prev_verified = bool(profile.cohort_verified)
        fields = payload.model_fields_set
        if "degree_program" in fields:
            profile.degree_program = payload.degree_program.strip() if payload.degree_program else None
        if "branch" in fields:
            profile.branch = payload.branch.strip() if payload.branch else None
        if "academic_year" in fields:
            profile.academic_year = payload.academic_year
        if "semester" in fields:
            profile.semester = payload.semester
        if "graduation_year" in fields:
            profile.graduation_year = payload.graduation_year
        profile.cohort_verified = payload.cohort_verified

        db.add(
            AuditLog(
                institution_id=admin.institution_id,
                actor_user_id=admin.id,
                action="cohort_verified" if payload.cohort_verified else "cohort_verification_revoked",
                resource_type="user_profile",
                resource_id=str(profile.id),
                metadata_json={
                    "user_id": str(target.id),
                    "previous_verified": prev_verified,
                    "new_verified": payload.cohort_verified,
                    "branch": profile.branch,
                    "academic_year": profile.academic_year,
                    "semester": profile.semester,
                    "graduation_year": profile.graduation_year,
                    "reason": payload.reason.strip() if payload.reason else None,
                },
            )
        )
        db.commit()
        db.refresh(target)
        db.refresh(profile)
        return self._to_detail(target, profile)

    def initiate_password_recovery(
        self,
        db: Session,
        admin: User,
        student_id: uuid.UUID,
    ) -> PasswordRecoveryInitResponse:
        target, _ = self._get_student_and_profile(db, admin, student_id)
        if target.role != "student":
            raise AuthorizationError("Password recovery endpoint manages student accounts only.", code="forbidden_role")
        if not target.is_active or target.account_status in ("rejected", "suspended"):
            raise MotionError(
                "Password recovery cannot be initiated for rejected or suspended accounts.",
                code="account_unavailable",
                status_code=409,
            )

        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        now = datetime.now(UTC)
        expires_at = now + timedelta(minutes=30)

        token_row = PasswordResetToken(
            institution_id=admin.institution_id,
            user_id=target.id,
            initiated_by_user_id=admin.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        db.add(token_row)
        db.flush()

        db.add(
            AuditLog(
                institution_id=admin.institution_id,
                actor_user_id=admin.id,
                action="password_recovery_initiated",
                resource_type="user",
                resource_id=str(target.id),
                metadata_json={"token_id": str(token_row.id), "expires_at": expires_at.isoformat()},
            )
        )
        db.commit()
        return PasswordRecoveryInitResponse(
            reset_token=raw_token,
            expires_at=expires_at,
            instructions="Deliver this single-use reset token out-of-band after verifying the student's identity.",
        )

    def list_audit_logs(
        self,
        db: Session,
        admin: User,
        *,
        resource_id: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AuditLogListResponse:
        stmt = select(AuditLog).where(AuditLog.institution_id == admin.institution_id)
        if resource_id:
            stmt = stmt.where(AuditLog.resource_id == resource_id)
        stmt = stmt.order_by(AuditLog.created_at.desc())

        rows = list(db.scalars(stmt).all())
        total_items = len(rows)
        total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1
        start = (page - 1) * page_size
        page_rows = rows[start : start + page_size]

        return AuditLogListResponse(
            items=[
                AuditLogEntryResponse(
                    id=str(r.id),
                    actor_user_id=str(r.actor_user_id) if r.actor_user_id else None,
                    action=r.action,
                    resource_type=r.resource_type,
                    resource_id=r.resource_id,
                    metadata_json=dict(r.metadata_json or {}),
                    created_at=r.created_at,
                )
                for r in page_rows
            ],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total_items,
                total_pages=total_pages,
                has_next=page < total_pages and total_items > 0,
                has_prev=page > 1,
            ),
        )
