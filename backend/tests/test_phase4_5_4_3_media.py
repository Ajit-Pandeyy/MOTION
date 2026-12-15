import io
import uuid
from collections.abc import Generator
from email.message import EmailMessage
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.cli import provision_admin
from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.rate_limit import get_rate_limiter
from app.core.security import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, hash_password, sign_payload
from app.main import app
from app.modules.announcements_moderation.models import Announcement
from app.modules.classification_extraction.llm_adapter import MockLLMAdapter
from app.modules.classification_extraction.models import AnnouncementCandidate
from app.modules.classification_extraction.pipeline import IntelligencePipelineService
from app.modules.ingestion_sync.email_parser import parse_msg_bytes
from app.modules.ingestion_sync.manual_import_service import ManualImportService
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.media.models import AnnouncementMedia, CandidateMedia, MediaAsset, SourceMessageMedia
from app.modules.users_institutions.models import Institution, User, UserProfile


def _make_png_bytes(width: int = 800, height: int = 1000, color: tuple[int, int, int] = (20, 40, 80)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=color)
    # Draw varied pixels so realistic PNG size exceeds the small-icon heuristic (>4KB).
    px = img.load()
    if px is not None:
        for y in range(0, height, 2):
            for x in range(0, width, 2):
                px[x, y] = ((color[0] + x) % 255, (color[1] + y) % 255, (color[2] + x + y) % 255)
    exif = img.getexif()
    exif[0x010F] = "TestCamera"
    img.save(buf, format="PNG", exif=exif.tobytes())
    return buf.getvalue()


def _make_jpeg_bytes(width: int = 100, height: int = 100) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=(180, 60, 40)).save(buf, format="JPEG")
    return buf.getvalue()


def _build_eml_with_media(
    subject: str,
    sender: str,
    body: str,
    images: list[tuple[str, str, bytes, str | None]] | None = None,
    include_unsafe: bool = False,
) -> bytes:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = "students@abes.ac.in"
    msg["Date"] = "Mon, 14 Dec 2026 10:00:00 +0530"
    msg.set_content(body)
    for fname, ctype, data, cid in images or []:
        maintype, subtype = ctype.split("/", 1)
        if cid:
            msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=fname, cid=f"<{cid}>")
        else:
            msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=fname)
    if include_unsafe:
        msg.add_attachment(
            b"<svg><script>alert(1)</script></svg>", maintype="image", subtype="svg+xml", filename="x.svg"
        )
        msg.add_attachment(b"not-a-real-image", maintype="image", subtype="png", filename="corrupt.png")
        msg.add_attachment(b"%PDF-1.4", maintype="application", subtype="pdf", filename="brochure.pdf")
    return msg.as_bytes()


@pytest.fixture
def media_env(tmp_path: Path) -> Generator[tuple[TestClient, sessionmaker, Settings, dict[str, str]], None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    settings = Settings(
        app_env="test",
        app_debug=True,
        secret_key="test-secret-key-media",
        csrf_secret="test-csrf-secret-media",
        media_storage_dir=str(tmp_path / "media_storage"),
        media_max_image_bytes=2_000_000,
        media_max_pixels=10_000_000,
        media_max_dimension=4000,
        media_max_images_per_message=5,
        microsoft_client_id="",
        microsoft_client_secret="",
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides.clear()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings
    get_rate_limiter().clear()

    with TestingSessionLocal() as db:
        admin = provision_admin(
            db,
            settings,
            email="admin@abes.ac.in",
            full_name="ABES Admin",
            institution_slug="abes",
            password="admin passphrase very secure",
        )
        abes = db.scalar(select(Institution).where(Institution.slug == "abes"))
        assert abes is not None

        other_inst = Institution(name="Other College", slug="other", domain="other.edu")
        db.add(other_inst)
        db.flush()

        student = User(
            institution_id=abes.id,
            email="student@abes.ac.in",
            display_name="Student One",
            role="student",
            account_status="approved",
            password_hash=hash_password("studentpass123"),
            is_active=True,
        )
        student2 = User(
            institution_id=abes.id,
            email="student2@abes.ac.in",
            display_name="Student Two",
            role="student",
            account_status="approved",
            password_hash=hash_password("studentpass123"),
            is_active=True,
        )
        outsider = User(
            institution_id=other_inst.id,
            email="outsider@other.edu",
            display_name="Outsider",
            role="student",
            account_status="approved",
            password_hash=hash_password("studentpass123"),
            is_active=True,
        )
        db.add_all([student, student2, outsider])
        db.flush()
        db.add(UserProfile(user_id=student.id, branch="CSE", graduation_year=2027, semester=5, cohort_verified=True))
        db.add(UserProfile(user_id=student2.id, branch="ECE", graduation_year=2027, semester=5, cohort_verified=False))
        db.commit()

        ids = {
            "admin": str(admin.id),
            "student": str(student.id),
            "student2": str(student2.id),
            "outsider": str(outsider.id),
            "abes_inst": str(abes.id),
            "other_inst": str(other_inst.id),
        }

    with TestClient(app) as client:
        yield client, TestingSessionLocal, settings, ids

    app.dependency_overrides.clear()


def _as(client: TestClient, settings: Settings, user_id: str, inst_id: str) -> dict[str, str]:
    client.cookies.clear()
    cookie = sign_payload({"user_id": user_id, "institution_id": inst_id, "session_version": 1}, settings.secret_key)
    client.cookies.set(SESSION_COOKIE_NAME, cookie)
    client.cookies.set(CSRF_COOKIE_NAME, f"csrf-{user_id}")
    return {"X-CSRF-Token": f"csrf-{user_id}"}


def test_msg_parser_extracts_images_with_null_bytes_and_cid() -> None:
    poster = _make_png_bytes(600, 800)
    fake_att_img = SimpleNamespace(
        data=poster,
        longFilename="poster.png\x00",
        shortFilename="poster.png",
        name="poster.png",
        mimetype="image/png",
        cid="<poster001@abes.ac.in>",
    )
    fake_att_pdf = SimpleNamespace(
        data=b"%PDF-1.4",
        longFilename="rules.pdf\x00",
        shortFilename="rules.pdf",
        name="rules.pdf",
        mimetype="application/pdf",
        cid=None,
    )
    fake_msg = SimpleNamespace(
        subject="Hackathon 2026",
        sender="events@abes.ac.in",
        date="Mon, 14 Dec 2026 10:00:00 +0530",
        messageId="<msg-1@abes.ac.in>",
        body="Register now for Hackathon 2026.",
        htmlBody=None,
        attachments=[fake_att_img, fake_att_pdf],
        close=lambda: None,
    )
    with patch("app.modules.ingestion_sync.email_parser.extract_msg.Message", return_value=fake_msg):
        parsed = parse_msg_bytes("hack.msg", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 32)
    assert len(parsed.images) == 1
    assert parsed.images[0].filename == "poster.png"
    assert parsed.images[0].content_id == "poster001@abes.ac.in"
    assert parsed.images[0].data == poster


def test_media_extraction_moderation_and_access_control(
    media_env: tuple[TestClient, sessionmaker, Settings, dict[str, str]],
) -> None:
    client, SessionLocal, settings, ids = media_env
    poster_bytes = _make_png_bytes(800, 1000)
    logo_bytes = _make_jpeg_bytes(80, 80)

    eml_bytes = _build_eml_with_media(
        subject="ABES HackNova 2026",
        sender="Tech Club <techclub@abes.ac.in>",
        body="Join ABES HackNova 2026! Register at https://abes.ac.in/hacknova before 2026-12-25.",
        images=[
            ("hacknova-poster.png", "image/png", poster_bytes, "cid-poster"),
            ("club-logo.jpg", "image/jpeg", logo_bytes, "cid-logo"),
        ],
        include_unsafe=True,
    )

    admin_headers = _as(client, settings, ids["admin"], ids["abes_inst"])

    res = client.post(
        "/api/v1/admin/imports",
        files=[("files", ("hacknova.eml", eml_bytes, "message/rfc822"))],
        headers=admin_headers,
    )
    assert res.status_code == 202, res.text

    with SessionLocal() as db:
        src = db.scalar(select(SourceMessage))
        assert src is not None
        # SVG, corrupt PNG, and PDF must be ignored; only the 2 valid images remain
        sm_rows = db.scalars(select(SourceMessageMedia).where(SourceMessageMedia.source_message_id == src.id)).all()
        assert len(sm_rows) == 2
        assets = db.scalars(select(MediaAsset)).all()
        assert len(assets) == 2
        logo_asset = next(a for a in assets if a.width == 80)
        poster_asset = next(a for a in assets if a.width == 800)
        assert logo_asset.is_likely_non_content is True
        assert poster_asset.is_likely_non_content is False

        # Run intelligence pipeline
        IntelligencePipelineService(MockLLMAdapter()).process_source_message(db, src.id)
        cand = db.scalar(select(AnnouncementCandidate).where(AnnouncementCandidate.source_message_id == src.id))
        assert cand is not None
        cand_id = str(cand.id)
        cm_rows = db.scalars(select(CandidateMedia).where(CandidateMedia.candidate_id == cand.id)).all()
        assert len(cm_rows) == 2
        assert all(not cm.is_selected for cm in cm_rows)

    # Unauthenticated access to media -> 401
    client.cookies.clear()
    assert client.get(f"/api/v1/media/{poster_asset.id}").status_code == 401
    # Student access to unmoderated media -> 403
    _as(client, settings, ids["student"], ids["abes_inst"])
    assert client.get(f"/api/v1/media/{poster_asset.id}").status_code == 403
    # Admin can preview unmoderated media -> 200
    admin_headers = _as(client, settings, ids["admin"], ids["abes_inst"])
    preview_res = client.get(f"/api/v1/media/{poster_asset.id}")
    assert preview_res.status_code == 200
    assert preview_res.headers["content-type"] == "image/png"
    # Outsider (different institution) -> 404
    _as(client, settings, ids["outsider"], ids["other_inst"])
    assert client.get(f"/api/v1/media/{poster_asset.id}").status_code == 404

    # Candidate detail includes extracted media with non-content flag
    admin_headers = _as(client, settings, ids["admin"], ids["abes_inst"])
    cand_detail = client.get(f"/api/v1/admin/candidates/{cand_id}")
    assert cand_detail.status_code == 200
    media_list = cand_detail.json()["media"]
    assert len(media_list) == 2

    # Publish candidate selecting ONLY the poster (excluding the small logo)
    pub_res = client.post(
        f"/api/v1/admin/candidates/{cand_id}/publish",
        json={
            "visibility": "COHORT",
            "branches": ["CSE"],
            "selected_media_ids": [str(poster_asset.id)],
            "primary_media_id": str(poster_asset.id),
        },
        headers=admin_headers,
    )
    assert pub_res.status_code == 200, pub_res.text
    ann_id = pub_res.json()["id"]
    assert len(pub_res.json()["media"]) == 1
    assert pub_res.json()["media"][0]["is_primary"] is True

    # Eligible verified CSE student can view poster -> 200; logo was NOT selected -> 403
    _as(client, settings, ids["student"], ids["abes_inst"])
    assert client.get(f"/api/v1/media/{poster_asset.id}").status_code == 200
    assert client.get(f"/api/v1/media/{logo_asset.id}").status_code == 403
    # Ineligible/unverified student2 cannot view COHORT announcement media -> 403
    _as(client, settings, ids["student2"], ids["abes_inst"])
    assert client.get(f"/api/v1/media/{poster_asset.id}").status_code == 403

    # Student feed includes media metadata
    _as(client, settings, ids["student"], ids["abes_inst"])
    feed_res = client.get("/api/v1/announcements")
    assert feed_res.status_code == 200
    assert len(feed_res.json()["items"]) == 1
    assert feed_res.json()["items"][0]["media"][0]["url"] == f"/api/v1/media/{poster_asset.id}"

    # Unpublishing announcement immediately revokes student media access
    admin_headers = _as(client, settings, ids["admin"], ids["abes_inst"])
    unpub_res = client.post(
        f"/api/v1/admin/announcements/{ann_id}/unpublish",
        headers=admin_headers,
    )
    assert unpub_res.status_code == 200
    _as(client, settings, ids["student"], ids["abes_inst"])
    assert client.get(f"/api/v1/media/{poster_asset.id}").status_code == 403


def test_media_backfill_and_sha256_dedup(
    media_env: tuple[TestClient, sessionmaker, Settings, dict[str, str]],
) -> None:
    client, SessionLocal, settings, ids = media_env
    poster_bytes = _make_png_bytes(700, 900)
    eml_text_only = _build_eml_with_media(
        subject="Campus Workshop",
        sender="Workshop <workshop@abes.ac.in>",
        body="Join our campus workshop at ABES on 2026-12-22.",
        images=[],
    )
    eml_with_poster = _build_eml_with_media(
        subject="Campus Workshop",
        sender="Workshop <workshop@abes.ac.in>",
        body="Join our campus workshop at ABES on 2026-12-22.",
        images=[("workshop-banner.png", "image/png", poster_bytes, "cid-ws")],
    )

    admin_headers = _as(client, settings, ids["admin"], ids["abes_inst"])
    with SessionLocal() as db:
        admin = db.get(User, uuid.UUID(ids["admin"]))
        assert admin is not None
        # Simulate an older text-only import (same subject/sender/body)
        batch = ManualImportService(settings).ingest_batch(db, admin, [("workshop.eml", eml_text_only)])
        assert batch.accepted_count == 1
        src = db.scalar(select(SourceMessage))
        assert src is not None
        IntelligencePipelineService(MockLLMAdapter()).process_source_message(db, src.id)
        cand = db.scalar(select(AnnouncementCandidate).where(AnnouncementCandidate.source_message_id == src.id))
        assert cand is not None
        cand_id = str(cand.id)
        src_count_before = len(db.scalars(select(SourceMessage)).all())

    # Publish text-only first
    pub_res = client.post(
        f"/api/v1/admin/candidates/{cand_id}/publish",
        json={"visibility": "PUBLIC"},
        headers=admin_headers,
    )
    assert pub_res.status_code == 200
    ann_id = pub_res.json()["id"]
    assert pub_res.json()["media"] == []

    # Backfill media from the .eml containing the poster
    enrich_res = client.post(
        "/api/v1/admin/imports/enrich-media",
        files=[("files", ("workshop.eml", eml_with_poster, "message/rfc822"))],
        headers=admin_headers,
    )
    assert enrich_res.status_code == 200, enrich_res.text
    assert enrich_res.json()["enriched_count"] == 1
    assert enrich_res.json()["results"][0]["images_added"] == 1

    with SessionLocal() as db:
        # Must NOT create duplicate SourceMessage or Announcement
        assert len(db.scalars(select(SourceMessage)).all()) == src_count_before
        assert len(db.scalars(select(Announcement)).all()) == 1
        assert len(db.scalars(select(AnnouncementMedia)).all()) == 0  # Not auto-published!

    # Admin attaches the backfilled media via /admin/announcements/{id}/media
    media_mgmt = client.get(f"/api/v1/admin/announcements/{ann_id}/media")
    assert media_mgmt.status_code == 200
    avail = media_mgmt.json()["available"]
    assert len(avail) == 1
    asset_id = avail[0]["media_asset_id"]

    put_res = client.put(
        f"/api/v1/admin/announcements/{ann_id}/media",
        json={"selected_media_ids": [asset_id], "primary_media_id": asset_id},
        headers=admin_headers,
    )
    assert put_res.status_code == 200
    assert len(put_res.json()["selected"]) == 1


def test_msg_null_mime_unsafe_filename_and_cid_inline_extraction() -> None:
    poster = _make_png_bytes(773, 1280)
    fake_att = SimpleNamespace(
        data=poster,
        longFilename="../../poster-imlc.png\x00",
        shortFilename="poster.png\x00",
        name="poster.png\x00",
        mimetype="image/png\x00",
        cid="<9f273585-9d22-4f43-8cd3-fe5ee2243606\x00>",
    )
    fake_svg = SimpleNamespace(
        data=b"<svg/>",
        longFilename="badge.svg\x00",
        shortFilename="badge.svg",
        name="badge.svg",
        mimetype="image/svg+xml\x00",
        cid=None,
    )
    fake_msg = SimpleNamespace(
        subject="Opportunity to Participate in International Machine Learning Competition (IMLC) 2026",
        sender="dean@abes.ac.in",
        date="Mon, 14 Dec 2026 10:00:00 +0530",
        messageId="<imlc-1@abes.ac.in>",
        body="Opportunity to Participate in International Machine Learning Competition (IMLC) 2026.",
        htmlBody='<img src="cid:9f273585-9d22-4f43-8cd3-fe5ee2243606">',
        attachments=[fake_att, fake_svg],
        close=lambda: None,
    )
    with patch("app.modules.ingestion_sync.email_parser.extract_msg.Message", return_value=fake_msg):
        parsed = parse_msg_bytes("IMLC 2026.msg", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 32)
    assert len(parsed.images) == 1
    assert parsed.images[0].content_type == "image/png"
    assert parsed.images[0].content_id == "9f273585-9d22-4f43-8cd3-fe5ee2243606"
    assert parsed.images[0].data == poster


def test_competition_classification_vs_achievements_and_reevaluate_endpoint(
    media_env: tuple[TestClient, sessionmaker, Settings, dict[str, str]],
) -> None:
    from app.modules.classification_extraction.llm_adapter import classify_category_rule

    cat, sub, tags = classify_category_rule(
        "Opportunity to Participate in International Machine Learning Competition (IMLC) 2026\n"
        "Students are invited to participate in the International Machine Learning Competition."
    )
    assert cat == "hackathons_competitions"
    assert sub == "ml_competition"
    assert "machine-learning" in tags
    assert "competition" in tags

    assert classify_category_rule("ABES Datathon 2026: Register now")[0] == "hackathons_competitions"
    assert classify_category_rule("National Competitive Programming Contest")[0] == "hackathons_competitions"
    assert classify_category_rule("AI Innovation Challenge 2026")[0] == "hackathons_competitions"

    # Student achievement reporting a competition win must stay in student_achievements
    ach_cat, ach_sub, _ = classify_category_rule(
        "Congratulations! Our B.Tech team won 1st prize in the International Machine Learning Competition 2026."
    )
    assert ach_cat == "student_achievements"
    assert ach_sub == "competition_win"

    # Test re-evaluating a pending candidate that had legacy 'miscellaneous' + missing CandidateMedia
    client, SessionLocal, settings, ids = media_env
    poster = _make_png_bytes(773, 1280)
    eml = _build_eml_with_media(
        subject="Opportunity to Participate in International Machine Learning Competition (IMLC) 2026",
        sender="Events <events@abes.ac.in>",
        body="Students are invited to participate in IMLC 2026.",
        images=[("image.png", "image/png", poster, "cid-imlc")],
    )
    admin_headers = _as(client, settings, ids["admin"], ids["abes_inst"])
    res = client.post(
        "/api/v1/admin/imports",
        files=[("files", ("imlc.eml", eml, "message/rfc822"))],
        headers=admin_headers,
    )
    assert res.status_code == 202
    with SessionLocal() as db:
        src = db.scalar(select(SourceMessage))
        assert src is not None
        IntelligencePipelineService(MockLLMAdapter()).process_source_message(db, src.id)
        cand = db.scalar(select(AnnouncementCandidate).where(AnnouncementCandidate.source_message_id == src.id))
        assert cand is not None
        # Simulate stale-worker bug: legacy 'miscellaneous' category and missing CandidateMedia links
        cand.category = "miscellaneous"
        cand.subcategory = None
        cand.tags_json = []
        for cm in db.scalars(select(CandidateMedia).where(CandidateMedia.candidate_id == cand.id)).all():
            db.delete(cm)
        db.commit()
        cand_id = str(cand.id)

    reeval_res = client.post(f"/api/v1/admin/candidates/{cand_id}/re-evaluate", headers=admin_headers)
    assert reeval_res.status_code == 200, reeval_res.text
    body = reeval_res.json()
    assert body["category"] == "hackathons_competitions"
    assert body["subcategory"] == "ml_competition"
    assert body["review_status"] == "pending"
    assert len(body["media"]) == 1
    assert body["media"][0]["is_selected"] is False

