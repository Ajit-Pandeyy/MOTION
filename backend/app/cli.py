import argparse
import getpass
import sys
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session_factory
from app.core.errors import MotionError
from app.core.security import hash_password
from app.modules.authentication.service import parse_and_validate_institutional_email
from app.modules.background_jobs.models import AuditLog
from app.modules.users_institutions.models import Institution, User, UserProfile


def provision_admin(
    db: Session,
    settings: Settings,
    *,
    email: str,
    full_name: str,
    institution_slug: str,
    password: str,
) -> User:
    """Create an approved administrator account and record an AuditLog entry."""
    normalized_name = " ".join(full_name.split())
    if len(normalized_name) < 2 or len(normalized_name) > 200:
        raise MotionError("Full name must be between 2 and 200 characters.", code="invalid_name", status_code=422)

    slug = institution_slug.strip().lower()
    if slug != settings.allowed_institution_slug.lower():
        raise MotionError(
            f"Unsupported institution slug '{institution_slug}'. Expected '{settings.allowed_institution_slug}'.",
            code="invalid_institution",
            status_code=422,
        )

    normalized_email = parse_and_validate_institutional_email(email, settings.allowed_email_domain)

    if len(password) < 10 or len(password) > 256:
        raise MotionError("Password must be between 10 and 256 characters.", code="invalid_password", status_code=422)

    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise MotionError(
            f"Account '{normalized_email}' already exists (role={existing.role}, status={existing.account_status}). "
            "Refusing to overwrite or silently promote.",
            code="admin_conflict",
            status_code=409,
        )

    institution = db.scalar(select(Institution).where(Institution.slug == settings.allowed_institution_slug))
    if institution is None:
        institution = Institution(
            name=settings.allowed_institution_name,
            slug=settings.allowed_institution_slug,
            domain=settings.allowed_email_domain,
            timezone="Asia/Kolkata",
            settings_json={},
        )
        db.add(institution)
        db.flush()

    now = datetime.now(UTC)
    admin = User(
        institution_id=institution.id,
        email=normalized_email,
        display_name=normalized_name,
        password_hash=hash_password(password),
        role="admin",
        account_status="approved",
        approved_at=now,
        session_version=1,
        is_active=True,
    )
    db.add(admin)
    db.flush()

    db.add(
        UserProfile(
            user_id=admin.id,
            interests_json=[],
            skills_json=[],
            preferences_json={},
            cohort_verified=False,
            digest_enabled=False,
        )
    )
    db.add(
        AuditLog(
            institution_id=institution.id,
            actor_user_id=admin.id,
            action="admin_provisioned",
            resource_type="user",
            resource_id=str(admin.id),
            metadata_json={"role": "admin", "account_status": "approved", "via": "cli"},
        )
    )
    db.commit()
    db.refresh(admin)
    return admin


def promote_admin(db: Session, settings: Settings, *, email: str) -> User:
    """Explicitly promote an existing approved account to admin without deleting profile/bookmarks."""
    normalized_email = parse_and_validate_institutional_email(email, settings.allowed_email_domain)
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        raise MotionError(f"Account '{normalized_email}' not found.", code="user_not_found", status_code=404)
    if not user.is_active or user.account_status != "approved":
        raise MotionError(
            f"Account '{normalized_email}' must be active and approved before promotion.",
            code="invalid_promotion_state",
            status_code=409,
        )
    if user.role == "admin":
        raise MotionError(
            f"Account '{normalized_email}' is already an administrator.",
            code="already_admin",
            status_code=409,
        )

    prev_role = user.role
    user.role = "admin"
    user.session_version += 1
    db.add(
        AuditLog(
            institution_id=user.institution_id,
            actor_user_id=user.id,
            action="admin_promoted",
            resource_type="user",
            resource_id=str(user.id),
            metadata_json={"previous_role": prev_role, "new_role": "admin", "via": "cli"},
        )
    )
    db.commit()
    db.refresh(user)
    return user


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="MOTION administrative CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    create_cmd = sub.add_parser("create-admin", help="Provision an approved administrator account")
    create_cmd.add_argument("--email", help="Institutional email (@abes.ac.in)")
    create_cmd.add_argument("--name", help="Administrator full name")
    create_cmd.add_argument("--institution", default=None, help="Institution slug (default: abes)")

    promote_cmd = sub.add_parser("promote-admin", help="Explicitly promote an approved account to administrator")
    promote_cmd.add_argument("--email", help="Institutional email (@abes.ac.in)")

    retention_cmd = sub.add_parser("retention-cleanup", help="Enforce raw source-message retention policy")
    retention_cmd.add_argument("--institution", default=None, help="Institution slug (default: abes)")
    retention_cmd.add_argument("--days", type=int, default=None, help="Override retention window in days")
    retention_cmd.add_argument("--execute", action="store_true", help="Execute cleanup (default is dry-run)")

    args = parser.parse_args(argv)
    settings = get_settings()

    if args.command == "create-admin":
        email = args.email or input(f"Institutional email (@{settings.allowed_email_domain}): ").strip()
        full_name = args.name or input("Full name: ").strip()
        institution_slug = args.institution or (
            input(f"Institution slug [{settings.allowed_institution_slug}]: ").strip()
            or settings.allowed_institution_slug
        )
        password = getpass.getpass("Password (min 10 chars, hidden): ")
        confirm = getpass.getpass("Confirm password (hidden): ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            return 1

        session_factory = get_session_factory()
        with session_factory() as db:
            try:
                admin = provision_admin(
                    db,
                    settings,
                    email=email,
                    full_name=full_name,
                    institution_slug=institution_slug,
                    password=password,
                )
            except MotionError as exc:
                print(f"Error: {exc.message}", file=sys.stderr)
                return 1
        print(f"Created approved admin account: {admin.email} (id={admin.id}, institution={institution_slug})")
        return 0

    if args.command == "promote-admin":
        email = args.email or input(f"Existing approved account email (@{settings.allowed_email_domain}): ").strip()
        session_factory = get_session_factory()
        with session_factory() as db:
            try:
                user = promote_admin(db, settings, email=email)
            except MotionError as exc:
                print(f"Error: {exc.message}", file=sys.stderr)
                return 1
        print(f"Promoted {user.email} to admin (id={user.id}); active sessions invalidated.")
        return 0

    if args.command == "retention-cleanup":
        from app.modules.ingestion_sync.retention_service import RetentionService

        slug = (args.institution or settings.allowed_institution_slug).strip().lower()
        session_factory = get_session_factory()
        with session_factory() as db:
            inst = db.scalar(select(Institution).where(Institution.slug == slug))
            if inst is None:
                print(f"Error: Institution '{slug}' not found.", file=sys.stderr)
                return 1
            result = RetentionService(settings).run_cleanup(
                db,
                institution_id=inst.id,
                retention_days=args.days,
                dry_run=not args.execute,
            )
        mode = "EXECUTED" if not result.dry_run else "DRY-RUN"
        print(
            f"[{mode}] retention_days={result.retention_days} "
            f"scrubbed={result.expired_messages_scrubbed} "
            f"deleted={result.expired_messages_deleted} "
            f"media_deleted={result.unreferenced_media_deleted} "
            f"bytes_freed={result.media_bytes_freed}"
        )
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
