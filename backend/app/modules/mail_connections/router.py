import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import AuthorizationError, NotFoundError
from app.modules.authentication.dependencies import require_csrf, require_roles
from app.modules.authentication.msal_client import get_msal_client
from app.modules.background_jobs.models import AuditLog
from app.modules.ingestion_sync.models import SyncState
from app.modules.ingestion_sync.service import IngestionService
from app.modules.integrations.microsoft_graph.client import get_graph_client
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import User

router = APIRouter(prefix="/mail-connections", tags=["mail-connections"])


class MailConnectionSummary(BaseModel):
    id: str
    provider: str
    mailbox_email: str
    status: str
    last_synced_at: datetime | None
    last_sync_status: str
    messages_fetched_count: int


class SyncResultResponse(BaseModel):
    connection_id: str
    messages_fetched: int
    messages_created: int
    sync_mode: str
    delta_cursor_saved: bool


class GraphConfigStatusResponse(BaseModel):
    configured: bool
    mock_mode: bool
    has_connection: bool


def _is_configured_value(val: str) -> bool:
    s = val.strip()
    return bool(s) and not s.startswith("replace-with")


@router.get("/status", response_model=GraphConfigStatusResponse)
def get_graph_status(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GraphConfigStatusResponse:
    configured = (
        _is_configured_value(settings.microsoft_client_id)
        and _is_configured_value(settings.microsoft_client_secret)
        and _is_configured_value(settings.microsoft_tenant_id)
    )
    has_conn = (
        db.scalar(
            select(MailConnection).where(
                MailConnection.user_id == current_user.id,
                MailConnection.institution_id == current_user.institution_id,
                MailConnection.status == "connected",
            )
        )
        is not None
    )
    return GraphConfigStatusResponse(
        configured=configured,
        mock_mode=settings.microsoft_use_mock,
        has_connection=has_conn,
    )


@router.get("", response_model=list[MailConnectionSummary])
def list_mail_connections(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[MailConnectionSummary]:
    connections = db.scalars(
        select(MailConnection).where(
            MailConnection.user_id == current_user.id,
            MailConnection.institution_id == current_user.institution_id,
        )
    ).all()
    results: list[MailConnectionSummary] = []
    for conn in connections:
        sync_state = db.scalar(select(SyncState).where(SyncState.mail_connection_id == conn.id))
        results.append(
            MailConnectionSummary(
                id=str(conn.id),
                provider=conn.provider,
                mailbox_email=conn.mailbox_email,
                status=conn.status,
                last_synced_at=sync_state.last_synced_at if sync_state else None,
                last_sync_status=sync_state.last_sync_status if sync_state else "idle",
                messages_fetched_count=sync_state.messages_fetched_count if sync_state else 0,
            )
        )
    return results


@router.post(
    "/{connection_id}/sync",
    response_model=SyncResultResponse,
    dependencies=[Depends(require_csrf)],
)
def trigger_sync(
    connection_id: uuid.UUID,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SyncResultResponse:
    service = IngestionService(
        settings=settings,
        msal_client=get_msal_client(settings),
        graph_client=get_graph_client(settings),
    )
    summary = service.sync_connection(db=db, current_user=current_user, connection_id=connection_id)
    return SyncResultResponse(
        connection_id=summary.connection_id,
        messages_fetched=summary.messages_fetched,
        messages_created=summary.messages_created,
        sync_mode=summary.sync_mode,
        delta_cursor_saved=summary.delta_cursor_saved,
    )


@router.post(
    "/{connection_id}/disconnect",
    dependencies=[Depends(require_csrf)],
)
def disconnect_mail_connection(
    connection_id: uuid.UUID,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    connection = db.get(MailConnection, connection_id)
    if connection is None:
        raise NotFoundError("Mail connection not found.")
    if connection.user_id != current_user.id or connection.institution_id != current_user.institution_id:
        raise AuthorizationError("Cannot disconnect another user's mail connection.")

    connection.status = "disconnected"
    connection.encrypted_token_cache = None
    connection.disconnected_at = datetime.now(UTC)

    db.add(
        AuditLog(
            institution_id=current_user.institution_id,
            actor_user_id=current_user.id,
            action="microsoft_mailbox_disconnected",
            resource_type="mail_connection",
            resource_id=str(connection.id),
            metadata_json={},
        )
    )
    db.commit()
    return {"status": "disconnected", "connection_id": str(connection.id)}
