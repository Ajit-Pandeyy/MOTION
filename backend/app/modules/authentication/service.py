import hashlib
import re
import secrets
from datetime import UTC, datetime
from email.utils import parseaddr

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AuthorizationError, MotionError
from app.core.security import encrypt_token_cache, hash_password, sign_payload, verify_password
from app.modules.authentication.msal_client import MsalClientProtocol
from app.modules.background_jobs.models import AuditLog
from app.modules.ingestion_sync.models import SyncState
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import Institution, PasswordResetToken, User, UserProfile

_EMAIL_LOCAL_RE = re.compile(r"^[a-z0-9._+-]{1,64}$")


def parse_and_validate_institutional_email(raw_email: str, allowed_domain: str) -> str:
    """Parse email strictly and enforce exact institutional domain match."""
    cleaned = raw_email.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned) or "<" in cleaned or ">" in cleaned:
        raise MotionError(
            f"Enter a valid @{allowed_domain} email address.",
            code="invalid_email",
            status_code=422,
        )
    display, addr = parseaddr(cleaned)
    if display or addr != cleaned or addr.count("@") != 1:
        raise MotionError(
            f"Enter a valid @{allowed_domain} email address.",
            code="invalid_email",
            status_code=422,
        )
    local, domain = addr.lower().split("@", 1)
    if not _EMAIL_LOCAL_RE.match(local) or domain != allowed_domain.lower():
        raise MotionError(
            f"Registration is restricted to exact @{allowed_domain} email addresses.",
            code="invalid_email_domain",
            status_code=422,
        )
    return f"{local}@{domain}"


class AuthService:
    """Handles independent MOTION registration/login, session issuance, and admin-only MSAL binding."""

    def __init__(self, settings: Settings, msal_client: MsalClientProtocol | None = None) -> None:
        self._settings = settings
        self._msal = msal_client

    def issue_session_token(self, user: User) -> str:
        return sign_payload(
            {
                "user_id": str(user.id),
                "institution_id": str(user.institution_id),
                "session_version": user.session_version,
            },
            self._settings.secret_key,
        )

    def register_student(
        self,
        db: Session,
        *,
        full_name: str,
        email: str,
        institution_slug: str,
        password: str,
    ) -> User:
        normalized_name = " ".join(full_name.split())
        if len(normalized_name) < 2 or len(normalized_name) > 200:
            raise MotionError("Full name must be between 2 and 200 characters.", code="invalid_name", status_code=422)

        if institution_slug.strip().lower() != self._settings.allowed_institution_slug.lower():
            raise MotionError("Unsupported institution selection.", code="invalid_institution", status_code=422)

        normalized_email = parse_and_validate_institutional_email(email, self._settings.allowed_email_domain)

        if len(password) < 10 or len(password) > 256:
            raise MotionError(
                "Password must be between 10 and 256 characters.",
                code="invalid_password",
                status_code=422,
            )

        existing = db.scalar(select(User).where(User.email == normalized_email))
        if existing is not None:
            raise MotionError(
                "An account with this email address already exists.",
                code="email_already_registered",
                status_code=409,
            )

        institution = db.scalar(
            select(Institution).where(Institution.slug == self._settings.allowed_institution_slug)
        )
        if institution is None:
            institution = Institution(
                name=self._settings.allowed_institution_name,
                slug=self._settings.allowed_institution_slug,
                domain=self._settings.allowed_email_domain,
                timezone="Asia/Kolkata",
                settings_json={},
            )
            db.add(institution)
            db.flush()

        user = User(
            institution_id=institution.id,
            email=normalized_email,
            display_name=normalized_name,
            password_hash=hash_password(password),
            role="student",
            account_status="pending_approval",
            session_version=1,
            is_active=True,
        )
        db.add(user)
        db.flush()

        db.add(
            UserProfile(
                user_id=user.id,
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
                actor_user_id=user.id,
                action="student_registered",
                resource_type="user",
                resource_id=str(user.id),
                metadata_json={"account_status": "pending_approval"},
            )
        )
        db.commit()
        db.refresh(user)
        return user

    def authenticate_student(self, db: Session, *, email: str, password: str) -> tuple[User, str]:
        normalized_email = email.strip().lower()
        user = db.scalar(select(User).where(User.email == normalized_email)) if normalized_email else None
        ok = verify_password(user.password_hash if user else None, password)
        if not ok or user is None:
            raise MotionError("Invalid email or password.", code="invalid_credentials", status_code=401)

        if not user.is_active or user.account_status in ("rejected", "suspended"):
            raise AuthorizationError(
                "This account is not permitted to sign in.",
                code="account_unavailable",
            )

        user.last_login_at = datetime.now(UTC)
        db.commit()
        db.refresh(user)
        return user, self.issue_session_token(user)

    def complete_password_reset(self, db: Session, *, token: str, new_password: str) -> None:
        if len(new_password) < 10 or len(new_password) > 256:
            raise MotionError(
                "Password must be between 10 and 256 characters.",
                code="invalid_password",
                status_code=422,
            )

        token_hash = hashlib.sha256(token.strip().encode("utf-8")).hexdigest()
        now = datetime.now(UTC)

        # Atomic single-use token consumption
        stmt = (
            update(PasswordResetToken)
            .where(
                PasswordResetToken.token_hash == token_hash,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at >= now,
            )
            .values(used_at=now)
        )
        result = db.execute(stmt)
        if result.rowcount != 1:
            db.rollback()
            raise MotionError(
                "Invalid, expired, or already used password reset token.",
                code="invalid_reset_token",
                status_code=400,
            )

        token_row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
        if token_row is None:
            db.rollback()
            raise MotionError("Invalid password reset token.", code="invalid_reset_token", status_code=400)

        user = db.get(User, token_row.user_id)
        if user is None or not user.is_active or user.account_status in ("rejected", "suspended"):
            db.rollback()
            raise AuthorizationError(
                "This account is not permitted to reset its password.",
                code="account_unavailable",
            )

        user.password_hash = hash_password(new_password)
        user.session_version += 1
        db.add(
            AuditLog(
                institution_id=user.institution_id,
                actor_user_id=user.id,
                action="password_recovery_completed",
                resource_type="user",
                resource_id=str(user.id),
                metadata_json={"token_id": str(token_row.id)},
            )
        )
        db.commit()

    def start_microsoft_login(self) -> tuple[str, str]:
        if self._msal is None:
            raise MotionError("Microsoft client not configured.", code="configuration_error", status_code=500)
        state = secrets.token_urlsafe(24)
        url = self._msal.get_authorization_url(state=state)
        return url, state

    def bind_admin_mailbox(self, db: Session, *, admin_user: User, code: str) -> MailConnection:
        """Bind an authorized Microsoft Graph mailbox connection to an existing authenticated admin."""
        if self._msal is None:
            raise MotionError("Microsoft client not configured.", code="configuration_error", status_code=500)
        token_result = self._msal.exchange_code(code)
        email = token_result.email.strip().lower()
        if not email or "@" not in email:
            raise MotionError(
                "Microsoft account did not return a valid email address.",
                code="invalid_mailbox_identity",
                status_code=400,
            )

        encrypted_cache = encrypt_token_cache(token_result.serialized_cache, self._settings)
        connection = db.scalar(
            select(MailConnection).where(
                MailConnection.user_id == admin_user.id,
                MailConnection.provider == "microsoft_graph",
                MailConnection.mailbox_email == email,
            )
        )
        if connection is None:
            connection = MailConnection(
                user_id=admin_user.id,
                institution_id=admin_user.institution_id,
                provider="microsoft_graph",
                external_account_id=token_result.account_id,
                mailbox_email=email,
                status="connected",
                encrypted_token_cache=encrypted_cache,
                last_error=None,
            )
            db.add(connection)
            db.flush()
            db.add(SyncState(mail_connection_id=connection.id, last_sync_status="idle", messages_fetched_count=0))
        else:
            connection.external_account_id = token_result.account_id
            connection.status = "connected"
            connection.encrypted_token_cache = encrypted_cache
            connection.last_error = None
            connection.disconnected_at = None
            connection.connected_at = datetime.now(UTC)

        db.add(
            AuditLog(
                institution_id=admin_user.institution_id,
                actor_user_id=admin_user.id,
                action="admin_mailbox_connected",
                resource_type="mail_connection",
                resource_id=str(connection.id),
                metadata_json={"provider": "microsoft_graph"},
            )
        )
        db.commit()
        db.refresh(connection)
        return connection
