import secrets
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import MotionError
from app.core.security import encrypt_token_cache, sign_payload
from app.modules.authentication.msal_client import MsalClientProtocol
from app.modules.background_jobs.models import AuditLog
from app.modules.ingestion_sync.models import SyncState
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import Institution, User, UserProfile


class AuthService:
    """Handles Microsoft Entra ID login, session issuance, and user provisioning."""

    def __init__(self, settings: Settings, msal_client: MsalClientProtocol) -> None:
        self._settings = settings
        self._msal = msal_client

    def start_microsoft_login(self) -> tuple[str, str]:
        state = secrets.token_urlsafe(24)
        url = self._msal.get_authorization_url(state=state)
        return url, state

    def complete_microsoft_login(self, db: Session, code: str) -> tuple[User, MailConnection, str]:
        token_result = self._msal.exchange_code(code)
        email = token_result.email.strip().lower()
        if not email or "@" not in email:
            raise MotionError(
                "Microsoft account did not return a valid email address.",
                code="invalid_mailbox_identity",
                status_code=400,
            )

        domain = email.split("@", 1)[1]
        institution = db.scalar(select(Institution).where(Institution.domain == domain))
        if institution is None:
            slug = domain.replace(".", "-")
            institution = Institution(
                name=domain.split(".")[0].upper(),
                slug=slug,
                domain=domain,
                timezone="Asia/Kolkata",
                settings_json={},
            )
            db.add(institution)
            db.flush()

        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                institution_id=institution.id,
                email=email,
                display_name=token_result.display_name or email,
                role="student",
                is_active=True,
            )
            db.add(user)
            db.flush()
            db.add(UserProfile(user_id=user.id, interests_json=[], digest_enabled=False))

        encrypted_cache = encrypt_token_cache(token_result.serialized_cache, self._settings)

        connection = db.scalar(
            select(MailConnection).where(
                MailConnection.user_id == user.id,
                MailConnection.provider == "microsoft_graph",
                MailConnection.mailbox_email == email,
            )
        )
        if connection is None:
            connection = MailConnection(
                user_id=user.id,
                institution_id=institution.id,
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
                institution_id=institution.id,
                actor_user_id=user.id,
                action="microsoft_mailbox_connected",
                resource_type="mail_connection",
                resource_id=str(connection.id),
                metadata_json={"provider": "microsoft_graph", "scopes": ["Mail.Read"]},
            )
        )
        db.commit()
        db.refresh(user)
        db.refresh(connection)

        session_token = sign_payload(
            {"user_id": str(user.id), "institution_id": str(institution.id)},
            self._settings.secret_key,
        )
        return user, connection, session_token
