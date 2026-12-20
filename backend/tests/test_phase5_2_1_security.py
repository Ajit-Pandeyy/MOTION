import io
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings, validate_production_settings
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import create_app
from app.modules.announcements_moderation.models import Announcement, AnnouncementSource
from app.modules.background_jobs.models import AuditLog
from app.modules.ingestion_sync.email_parser import parse_eml_bytes, sanitize_filename
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.ingestion_sync.retention_service import RetentionService
from app.modules.media.models import AnnouncementMedia, MediaAsset, SourceMessageMedia
from app.modules.media.service import MediaService
from app.modules.media.storage import LocalMediaStorage
from app.modules.users_institutions.models import Institution, User, UserProfile


def _make_png_bytes(width: int = 80, height: int = 80, color: tuple[int, int, int] = (20, 40, 80)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


def _setup_sqlite_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return SessionLocal


def test_extended_production_config_validation() -> None:
    base = dict(
        app_env="production",
        app_debug=False,
        secret_key="strong-prod-secret-key-value",
        csrf_secret="strong-prod-csrf-secret-value",
        token_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        session_cookie_secure=True,
        frontend_origin="https://motion.abes.ac.in",
        backend_base_url="https://motion.abes.ac.in",
        database_url="postgresql+psycopg://motion:strong-prod-db-password@db.internal:5432/motion",
        llm_provider="none",
    )

    with pytest.raises(ValueError, match="FRONTEND_ORIGIN"):
        validate_production_settings(Settings(**{**base, "frontend_origin": "http://localhost:5173"}))

    with pytest.raises(ValueError, match="BACKEND_BASE_URL"):
        validate_production_settings(Settings(**{**base, "backend_base_url": "http://motion.abes.ac.in"}))

    with pytest.raises(ValueError, match="DATABASE_URL"):
        validate_production_settings(
            Settings(**{**base, "database_url": "postgresql+psycopg://motion:motion_dev_password@localhost:5432/motion"})
        )

    with pytest.raises(ValueError, match="LLM_PROVIDER=mock"):
        validate_production_settings(Settings(**{**base, "llm_provider": "mock"}))

    # Manual-import mode must succeed without Microsoft Graph credentials
    validate_production_settings(Settings(**{**base, "microsoft_client_id": "", "microsoft_client_secret": ""}))


def test_retention_cleanup_preserves_canonical_and_approved_media(tmp_path: Path) -> None:
    SessionLocal = _setup_sqlite_session()
    settings = Settings(app_env="test", source_retention_days=90, media_storage_dir=str(tmp_path))
    storage = LocalMediaStorage(tmp_path)
    now = datetime.now(UTC)
    expired_at = now - timedelta(days=5)
    future_at = now + timedelta(days=30)

    with SessionLocal() as db:
        inst = Institution(name="ABES Engineering College", slug="abes", domain="abes.ac.in")
        db.add(inst)
        db.flush()

        admin = User(
            institution_id=inst.id,
            email="admin@abes.ac.in",
            display_name="Admin",
            role="admin",
            account_status="approved",
            password_hash=hash_password("StrongAdmin!2026"),
        )
        db.add(admin)
        db.flush()

        # 1. Expired source message WITH canonical announcement + approved poster
        src_linked = SourceMessage(
            institution_id=inst.id,
            owner_user_id=admin.id,
            ingestion_source_type="manual_import",
            external_message_id="msg-linked-expired",
            sender_email="tpo@abes.ac.in",
            sender_name="TPO",
            subject="Expired Raw Linked",
            received_at=now - timedelta(days=95),
            raw_body_text="Confidential raw body",
            normalized_text="Normalized raw body",
            extracted_urls_json=["https://abes.ac.in/apply"],
            retention_expires_at=expired_at,
        )
        # 2. Expired source message WITHOUT canonical provenance + orphan media
        src_orphan = SourceMessage(
            institution_id=inst.id,
            owner_user_id=admin.id,
            ingestion_source_type="manual_import",
            external_message_id="msg-orphan-expired",
            sender_email="noise@abes.ac.in",
            subject="Expired Orphan",
            received_at=now - timedelta(days=95),
            raw_body_text="Noise body",
            normalized_text="Noise",
            retention_expires_at=expired_at,
        )
        # 3. Active non-expired source message
        src_active = SourceMessage(
            institution_id=inst.id,
            owner_user_id=admin.id,
            ingestion_source_type="manual_import",
            external_message_id="msg-active",
            sender_email="tpo@abes.ac.in",
            subject="Active",
            received_at=now - timedelta(days=2),
            raw_body_text="Active body",
            normalized_text="Active",
            retention_expires_at=future_at,
        )
        db.add_all([src_linked, src_orphan, src_active])
        db.flush()

        ann = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="fp-retained-1",
            title="Preserved Canonical Announcement",
            description="Must survive retention cleanup.",
            category="internships_placements",
            visibility="PUBLIC",
            publication_status="published",
            published_at=now - timedelta(days=90),
        )
        db.add(ann)
        db.flush()
        db.add(AnnouncementSource(announcement_id=ann.id, source_message_id=src_linked.id))

        kept_bytes = _make_png_bytes(100, 100, (10, 20, 30))
        orphan_bytes = _make_png_bytes(100, 100, (90, 10, 10))
        storage.put("kept.png", kept_bytes)
        storage.put("orphan.png", orphan_bytes)

        kept_asset = MediaAsset(
            institution_id=inst.id,
            sha256="a" * 64,
            storage_key="kept.png",
            content_type="image/png",
            file_size=len(kept_bytes),
            width=100,
            height=100,
        )
        orphan_asset = MediaAsset(
            institution_id=inst.id,
            sha256="b" * 64,
            storage_key="orphan.png",
            content_type="image/png",
            file_size=len(orphan_bytes),
            width=100,
            height=100,
        )
        db.add_all([kept_asset, orphan_asset])
        db.flush()

        db.add(AnnouncementMedia(announcement_id=ann.id, media_asset_id=kept_asset.id, is_primary=True))
        db.add(SourceMessageMedia(source_message_id=src_linked.id, media_asset_id=kept_asset.id))
        db.add(SourceMessageMedia(source_message_id=src_orphan.id, media_asset_id=orphan_asset.id))
        db.commit()

        svc = RetentionService(settings)
        dry = svc.run_cleanup(db, institution_id=inst.id, actor_user_id=admin.id, dry_run=True, now=now)
        assert dry.dry_run is True
        assert dry.expired_messages_scrubbed == 1
        assert dry.expired_messages_deleted == 1
        assert dry.unreferenced_media_deleted == 1
        assert storage.exists("orphan.png")

        executed = svc.run_cleanup(db, institution_id=inst.id, actor_user_id=admin.id, dry_run=False, now=now)
        assert executed.dry_run is False
        assert executed.expired_messages_scrubbed == 1
        assert executed.expired_messages_deleted == 1
        assert executed.unreferenced_media_deleted == 1

        # Idempotent second run
        second = svc.run_cleanup(db, institution_id=inst.id, actor_user_id=admin.id, dry_run=False, now=now)
        assert second.expired_messages_scrubbed == 0
        assert second.expired_messages_deleted == 0
        assert second.unreferenced_media_deleted == 0

        # Canonical announcement + approved poster + active raw message remain intact
        assert db.get(Announcement, ann.id) is not None
        assert db.get(MediaAsset, kept_asset.id) is not None
        assert storage.exists("kept.png")
        assert not storage.exists("orphan.png")
        assert db.get(MediaAsset, orphan_asset.id) is None

        scrubbed = db.get(SourceMessage, src_linked.id)
        assert scrubbed is not None
        assert scrubbed.raw_body_text is None
        assert scrubbed.normalized_text is None
        assert db.get(SourceMessage, src_orphan.id) is None
        assert db.get(SourceMessage, src_active.id).raw_body_text == "Active body"

        audit = db.scalar(select(AuditLog).where(AuditLog.action == "retention_cleanup_executed"))
        assert audit is not None


def test_student_deactivation_and_permanent_deletion() -> None:
    SessionLocal = _setup_sqlite_session()
    settings = Settings(app_env="test")

    with SessionLocal() as db:
        inst = Institution(name="ABES Engineering College", slug="abes", domain="abes.ac.in")
        db.add(inst)
        db.flush()
        student = User(
            institution_id=inst.id,
            email="student.del@abes.ac.in",
            display_name="Delete Test",
            role="student",
            account_status="approved",
            password_hash=hash_password("StudentPass!2026"),
        )
        db.add(student)
        db.flush()
        db.add(UserProfile(user_id=student.id, branch="CSE"))
        db.commit()
        student_id = student.id

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings

    def override_db():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_db

    with TestClient(app) as client:
        csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "student.del@abes.ac.in", "password": "StudentPass!2026"},
            headers={"X-CSRF-Token": csrf},
        )
        assert login.status_code == 200
        csrf = login.json()["csrf_token"]

        # Wrong password rejected for permanent deletion
        bad_del = client.request(
            "DELETE",
            "/api/v1/profile/account",
            json={"password": "WrongPassword!"},
            headers={"X-CSRF-Token": csrf},
        )
        assert bad_del.status_code == 401

        # Correct password permanently deletes account & cascades profile
        good_del = client.request(
            "DELETE",
            "/api/v1/profile/account",
            json={"password": "StudentPass!2026"},
            headers={"X-CSRF-Token": csrf},
        )
        assert good_del.status_code == 200
        assert good_del.json()["status"] == "deleted"

    with SessionLocal() as db:
        assert db.get(User, student_id) is None
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "user_account_permanently_deleted"))
        assert audit is not None
        assert audit.resource_id == str(student_id)


def test_ingestion_and_media_security_boundaries(tmp_path: Path) -> None:
    # 1. Path traversal sanitization in filenames
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("..\\..\\evil\x00.png") == "evil.png"

    # 2. Spoofed .png extension with non-image payload is rejected by MediaService
    settings = Settings(app_env="test", media_storage_dir=str(tmp_path), media_max_pixels=10000)
    media_svc = MediaService(settings)
    with pytest.raises(ValueError):
        media_svc.validate_and_reencode(b"not-a-real-png-payload")

    # 3. Pixel-limit / decompression-bomb guard rejects oversized image dimensions
    big_png = _make_png_bytes(200, 200)  # 40,000 pixels > 10,000 limit
    with pytest.raises(ValueError):
        media_svc.validate_and_reencode(big_png)

    # 4. Remote HTTP images in EML HTML are never fetched into embedded attachments
    eml = (
        b"From: Events <events@abes.ac.in>\r\n"
        b"Subject: Remote Image Guard\r\n"
        b"Content-Type: text/html; charset=utf-8\r\n\r\n"
        b'<html><body><p>Event</p><img src="https://evil.example.com/tracker.png" /></body></html>'
    )
    parsed = parse_eml_bytes("remote.eml", eml)
    assert len(parsed.images) == 0
