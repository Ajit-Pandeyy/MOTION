import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.modules.authentication.dependencies import require_csrf, require_roles
from app.modules.ingestion_sync.manual_import_service import ManualImportService
from app.modules.ingestion_sync.models import ImportBatch
from app.modules.media.service import MediaService
from app.modules.users_institutions.models import User

import_router = APIRouter(prefix="/admin/imports", tags=["admin-imports"])


class ImportFileResult(BaseModel):
    filename: str
    status: str
    detail: str | None = None
    source_message_id: str | None = None


class ImportBatchResponse(BaseModel):
    id: str
    source_type: str
    status: str
    submitted_count: int
    accepted_count: int
    duplicate_count: int
    filtered_count: int
    processed_count: int
    failed_count: int
    candidates_created_count: int
    file_results: list[ImportFileResult]
    created_at: datetime
    completed_at: datetime | None


def _to_batch_response(b: ImportBatch) -> ImportBatchResponse:
    return ImportBatchResponse(
        id=str(b.id),
        source_type=b.source_type,
        status=b.status,
        submitted_count=b.submitted_count,
        accepted_count=b.accepted_count,
        duplicate_count=b.duplicate_count,
        filtered_count=b.filtered_count,
        processed_count=b.processed_count,
        failed_count=b.failed_count,
        candidates_created_count=b.candidates_created_count,
        file_results=[ImportFileResult(**r) for r in (b.file_results_json or [])],
        created_at=b.created_at,
        completed_at=b.completed_at,
    )


@import_router.post(
    "",
    response_model=ImportBatchResponse,
    status_code=202,
    dependencies=[Depends(require_csrf)],
)
async def create_import_batch(
    files: list[UploadFile] = File(...),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImportBatchResponse:
    payloads: list[tuple[str, bytes]] = []
    for f in files:
        raw = await f.read()
        payloads.append((f.filename or "upload.eml", raw))
    batch = ManualImportService(settings).ingest_batch(db, admin, payloads)
    return _to_batch_response(batch)


@import_router.get("", response_model=list[ImportBatchResponse])
def list_import_batches(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[ImportBatchResponse]:
    rows = ManualImportService(settings).list_batches(db, admin)
    return [_to_batch_response(b) for b in rows]


@import_router.get("/{batch_id}", response_model=ImportBatchResponse)
def get_import_batch(
    batch_id: uuid.UUID,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImportBatchResponse:
    batch = ManualImportService(settings).get_batch(db, admin, batch_id)
    return _to_batch_response(batch)


@import_router.post(
    "/{batch_id}/retry",
    response_model=ImportBatchResponse,
    dependencies=[Depends(require_csrf)],
)
def retry_import_batch(
    batch_id: uuid.UUID,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImportBatchResponse:
    batch = ManualImportService(settings).retry_failed_items(db, admin, batch_id)
    return _to_batch_response(batch)


class MediaEnrichFileResult(BaseModel):
    filename: str
    status: str
    images_added: int = 0
    detail: str | None = None


class MediaEnrichResponse(BaseModel):
    submitted_count: int
    enriched_count: int
    results: list[MediaEnrichFileResult]


@import_router.post(
    "/enrich-media",
    response_model=MediaEnrichResponse,
    dependencies=[Depends(require_csrf)],
)
async def enrich_existing_sources_media(
    files: list[UploadFile] = File(...),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MediaEnrichResponse:
    payloads: list[tuple[str, bytes]] = []
    for f in files:
        raw = await f.read()
        payloads.append((f.filename or "upload.eml", raw))
    results = MediaService(settings).enrich_existing_sources(db, admin, payloads)
    enriched_count = sum(1 for r in results if r.get("status") == "enriched")
    return MediaEnrichResponse(
        submitted_count=len(files),
        enriched_count=enriched_count,
        results=[
            MediaEnrichFileResult(
                filename=r["filename"],
                status=r["status"],
                images_added=int(r.get("media_added", 0)),
                detail=r.get("detail"),
            )
            for r in results
        ],
    )
