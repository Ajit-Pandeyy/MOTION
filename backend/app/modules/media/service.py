import hashlib
import io
import logging
import uuid
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.modules.background_jobs.models import AuditLog
from app.modules.classification_extraction.models import AnnouncementCandidate
from app.modules.ingestion_sync.email_parser import parse_email_upload, sanitize_filename
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.media.models import CandidateMedia, MediaAsset, SourceMessageMedia
from app.modules.media.storage import LocalMediaStorage, MediaStorageProtocol
from app.modules.users_institutions.models import User

logger = logging.getLogger("motion.media")

_FORMAT_MAP: dict[str, tuple[str, str]] = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


@dataclass(frozen=True)
class RawImageAttachment:
    filename: str | None
    content_type: str | None
    content_id: str | None
    data: bytes


@dataclass(frozen=True)
class ValidatedImage:
    clean_bytes: bytes
    content_type: str
    ext: str
    width: int
    height: int
    sha256: str
    is_likely_non_content: bool


def get_media_storage(settings: Settings) -> MediaStorageProtocol:
    return LocalMediaStorage(settings.media_storage_dir)


class MediaService:
    """Validates, re-encodes, deduplicates, stores, and associates email poster media."""

    def __init__(self, settings: Settings, storage: MediaStorageProtocol | None = None) -> None:
        self._settings = settings
        self._storage = storage or get_media_storage(settings)

    def validate_and_reencode(self, raw_bytes: bytes) -> ValidatedImage:
        if not raw_bytes or len(raw_bytes) > self._settings.media_max_image_bytes:
            raise ValueError("Image is empty or exceeds maximum allowed size.")

        Image.MAX_IMAGE_PIXELS = self._settings.media_max_pixels
        try:
            with Image.open(io.BytesIO(raw_bytes)) as probe:
                fmt = (probe.format or "").upper()
                probe.verify()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
            raise ValueError("Corrupted, unsupported, or oversized image.") from exc

        if fmt not in _FORMAT_MAP:
            raise ValueError(f"Unsupported image format: {fmt}")

        content_type, ext = _FORMAT_MAP[fmt]
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                normalized = ImageOps.exif_transpose(img)
                width, height = normalized.size
                if (
                    width <= 0
                    or height <= 0
                    or width > self._settings.media_max_dimension
                    or height > self._settings.media_max_dimension
                    or (width * height) > self._settings.media_max_pixels
                ):
                    raise ValueError("Image pixel dimensions exceed allowed limits.")

                out = io.BytesIO()
                if fmt == "JPEG":
                    if normalized.mode not in ("RGB", "L"):
                        normalized = normalized.convert("RGB")
                    normalized.save(out, format="JPEG", quality=88, optimize=True)
                elif fmt == "PNG":
                    if normalized.mode not in ("RGB", "RGBA", "L", "LA", "P"):
                        normalized = normalized.convert("RGBA")
                    normalized.save(out, format="PNG", optimize=True)
                else:
                    if normalized.mode not in ("RGB", "RGBA"):
                        normalized = normalized.convert("RGBA")
                    normalized.save(out, format="WEBP", quality=88)
                clean_bytes = out.getvalue()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
            raise ValueError("Failed to decode and re-encode image.") from exc

        sha = hashlib.sha256(clean_bytes).hexdigest()
        is_likely_non_content = min(width, height) < 120 or (width * height) < 25_000 or len(clean_bytes) < 4096
        return ValidatedImage(
            clean_bytes=clean_bytes,
            content_type=content_type,
            ext=ext,
            width=width,
            height=height,
            sha256=sha,
            is_likely_non_content=is_likely_non_content,
        )

    def ingest_source_media(
        self,
        db: Session,
        source: SourceMessage,
        raw_images: list[RawImageAttachment],
        ingestion_source_type: str = "manual_import",
    ) -> list[SourceMessageMedia]:
        created_links: list[SourceMessageMedia] = []
        existing_count = len(
            db.scalars(select(SourceMessageMedia).where(SourceMessageMedia.source_message_id == source.id)).all()
        )
        order = existing_count

        for att in raw_images:
            if order >= self._settings.media_max_images_per_message:
                break
            try:
                validated = self.validate_and_reencode(att.data)
            except ValueError as exc:
                logger.info("Skipped invalid media attachment", extra={"reason": str(exc)})
                continue

            asset = db.scalar(
                select(MediaAsset).where(
                    MediaAsset.institution_id == source.institution_id,
                    MediaAsset.sha256 == validated.sha256,
                )
            )
            if asset is None:
                storage_key = f"{source.institution_id}/{uuid.uuid4()}.{validated.ext}"
                self._storage.put(storage_key, validated.clean_bytes)
                asset = MediaAsset(
                    institution_id=source.institution_id,
                    sha256=validated.sha256,
                    storage_key=storage_key,
                    content_type=validated.content_type,
                    file_size=len(validated.clean_bytes),
                    width=validated.width,
                    height=validated.height,
                    is_likely_non_content=validated.is_likely_non_content,
                )
                db.add(asset)
                db.flush()

            link = db.scalar(
                select(SourceMessageMedia).where(
                    SourceMessageMedia.source_message_id == source.id,
                    SourceMessageMedia.media_asset_id == asset.id,
                )
            )
            if link is None:
                link = SourceMessageMedia(
                    source_message_id=source.id,
                    media_asset_id=asset.id,
                    original_filename=sanitize_filename(att.filename) if att.filename else None,
                    content_id=(att.content_id or "")[:255] or None,
                    ingestion_source_type=ingestion_source_type,
                    display_order=order,
                )
                db.add(link)
                db.flush()
                created_links.append(link)
                order += 1

        return created_links

    def attach_source_media_to_candidates(self, db: Session, source_message_id: uuid.UUID) -> int:
        src_links = list(
            db.scalars(
                select(SourceMessageMedia)
                .where(SourceMessageMedia.source_message_id == source_message_id)
                .order_by(SourceMessageMedia.display_order.asc())
            ).all()
        )
        if not src_links:
            return 0

        candidates = list(
            db.scalars(
                select(AnnouncementCandidate).where(AnnouncementCandidate.source_message_id == source_message_id)
            ).all()
        )
        added = 0
        for cand in candidates:
            for sl in src_links:
                exists = db.scalar(
                    select(CandidateMedia).where(
                        CandidateMedia.candidate_id == cand.id,
                        CandidateMedia.media_asset_id == sl.media_asset_id,
                    )
                )
                if exists is None:
                    db.add(
                        CandidateMedia(
                            candidate_id=cand.id,
                            media_asset_id=sl.media_asset_id,
                            is_selected=False,
                            is_primary=False,
                            display_order=sl.display_order,
                        )
                    )
                    added += 1
        return added

    def enrich_existing_sources(
        self,
        db: Session,
        admin: User,
        files: list[tuple[str, bytes]],
    ) -> list[dict]:
        """Idempotently backfill media for previously imported .msg/.eml files without creating duplicates."""
        results: list[dict] = []
        for raw_name, raw_bytes in files:
            safe_name = sanitize_filename(raw_name)
            if not raw_bytes:
                results.append({"filename": safe_name, "status": "failed", "detail": "File is empty."})
                continue

            file_sha256 = hashlib.sha256(raw_bytes).hexdigest()
            try:
                parsed = parse_email_upload(safe_name, raw_bytes)
            except Exception as exc:
                results.append({"filename": safe_name, "status": "failed", "detail": str(exc)})
                continue

            src = db.scalar(
                select(SourceMessage).where(
                    SourceMessage.institution_id == admin.institution_id,
                    SourceMessage.source_file_sha256 == file_sha256,
                )
            )
            if src is None and parsed.internet_message_id:
                src = db.scalar(
                    select(SourceMessage).where(
                        SourceMessage.institution_id == admin.institution_id,
                        SourceMessage.internet_message_id == parsed.internet_message_id,
                    )
                )
            if src is None:
                src = db.scalar(
                    select(SourceMessage).where(
                        SourceMessage.institution_id == admin.institution_id,
                        SourceMessage.subject == parsed.subject,
                        SourceMessage.sender_email == parsed.sender_email,
                    )
                )

            if src is None:
                results.append(
                    {
                        "filename": safe_name,
                        "status": "not_found",
                        "detail": "No matching previously imported source message found.",
                    }
                )
                continue

            from app.modules.media.service import RawImageAttachment as MediaRaw

            raw_atts = [
                MediaRaw(
                    filename=img.filename,
                    content_type=img.content_type,
                    content_id=img.content_id,
                    data=img.data,
                )
                for img in parsed.images
            ]
            new_src_links = self.ingest_source_media(
                db, src, raw_atts, ingestion_source_type=src.ingestion_source_type
            )
            new_cand_links = self.attach_source_media_to_candidates(db, src.id)
            results.append(
                {
                    "filename": safe_name,
                    "status": "enriched",
                    "source_message_id": str(src.id),
                    "media_added": len(new_src_links),
                    "candidate_links_added": new_cand_links,
                }
            )

        db.add(
            AuditLog(
                institution_id=admin.institution_id,
                actor_user_id=admin.id,
                action="source_media_backfill_executed",
                resource_type="media_asset",
                resource_id=None,
                metadata_json={"files_submitted": len(files)},
            )
        )
        db.commit()
        return results
