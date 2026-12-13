from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AuthorizationError, MotionError, NotFoundError
from app.core.security import decrypt_token_cache, encrypt_token_cache
from app.modules.authentication.msal_client import MsalClientProtocol
from app.modules.background_jobs.models import AuditLog
from app.modules.ingestion_sync.models import SourceMessage, SyncState
from app.modules.integrations.microsoft_graph.client import GraphClientProtocol
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import User


@dataclass(frozen=True)
class SyncRunSummary:
    connection_id: str
    messages_fetched: int
    messages_created: int
    sync_mode: str
    delta_cursor_saved: bool


class IngestionService:
    """Owner-scoped bounded initial sync and incremental Graph delta sync."""

    def __init__(
        self,
        settings: Settings,
        msal_client: MsalClientProtocol,
        graph_client: GraphClientProtocol,
    ) -> None:
        self._settings = settings
        self._msal = msal_client
        self._graph = graph_client

    def sync_connection(
        self,
        db: Session,
        current_user: User,
        connection_id,
        max_pages: int = 4,
        page_size: int = 25,
        max_messages: int = 100,
    ) -> SyncRunSummary:
        connection = db.get(MailConnection, connection_id)
        if connection is None:
            raise NotFoundError("Mail connection not found.")
        if connection.user_id != current_user.id or connection.institution_id != current_user.institution_id:
            raise AuthorizationError("Cannot access another user's mail connection.")
        if connection.status != "connected" or not connection.encrypted_token_cache:
            raise MotionError(
                "Mail connection is disconnected; reconnect required.",
                code="mailbox_disconnected",
                status_code=400,
            )

        raw_cache = decrypt_token_cache(connection.encrypted_token_cache, self._settings)
        token_result = self._msal.acquire_token_silent(raw_cache, connection.external_account_id)
        if token_result.serialized_cache != raw_cache:
            connection.encrypted_token_cache = encrypt_token_cache(token_result.serialized_cache, self._settings)

        sync_state = db.scalar(select(SyncState).where(SyncState.mail_connection_id == connection.id))
        if sync_state is None:
            sync_state = SyncState(mail_connection_id=connection.id, last_sync_status="idle", messages_fetched_count=0)
            db.add(sync_state)
            db.flush()

        sync_mode = "delta" if sync_state.delta_link else "initial"
        cursor = sync_state.delta_link
        fetched = 0
        created = 0
        pages = 0

        try:
            while pages < max_pages and fetched < max_messages:
                remaining = max_messages - fetched
                effective_top = min(page_size, remaining)
                page = self._graph.list_messages_delta(
                    access_token=token_result.access_token,
                    delta_link=cursor,
                    top=effective_top,
                )
                pages += 1
                fetched += len(page.messages)

                for msg in page.messages:
                    exists = db.scalar(
                        select(SourceMessage.id).where(
                            SourceMessage.mail_connection_id == connection.id,
                            SourceMessage.external_message_id == msg.external_message_id,
                        )
                    )
                    if exists is not None:
                        continue
                    retention_at = datetime.now(UTC) + timedelta(days=self._settings.source_retention_days)
                    db.add(
                        SourceMessage(
                            institution_id=current_user.institution_id,
                            owner_user_id=current_user.id,
                            mail_connection_id=connection.id,
                            external_message_id=msg.external_message_id,
                            internet_message_id=msg.internet_message_id,
                            sender_email=msg.sender_email,
                            sender_name=msg.sender_name,
                            subject=msg.subject,
                            received_at=msg.received_at,
                            raw_body_text=msg.body_text,
                            extracted_urls_json=[],
                            retention_expires_at=retention_at,
                        )
                    )
                    created += 1

                if page.delta_link:
                    sync_state.delta_link = page.delta_link
                    break
                if not page.next_link:
                    break
                cursor = page.next_link

            sync_state.last_synced_at = datetime.now(UTC)
            sync_state.last_sync_status = "completed"
            sync_state.messages_fetched_count += fetched
            connection.last_error = None
        except Exception as exc:
            sync_state.last_sync_status = "error"
            connection.last_error = str(exc)
            db.commit()
            raise

        db.add(
            AuditLog(
                institution_id=current_user.institution_id,
                actor_user_id=current_user.id,
                action="mailbox_synced",
                resource_type="mail_connection",
                resource_id=str(connection.id),
                metadata_json={"mode": sync_mode, "fetched": fetched, "created": created},
            )
        )
        db.commit()

        return SyncRunSummary(
            connection_id=str(connection.id),
            messages_fetched=fetched,
            messages_created=created,
            sync_mode=sync_mode,
            delta_cursor_saved=bool(sync_state.delta_link),
        )
