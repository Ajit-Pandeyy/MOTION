from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from alembic import command


def test_alembic_0002_upgrade_and_downgrade_with_legacy_mapping(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{db_path}"
    backend_dir = Path(__file__).resolve().parents[1]

    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    monkeypatch.setenv("DATABASE_URL", db_url)

    # Clear cached settings/engine if any, by passing url directly via alembic.ini + env
    from app.core import config as core_config

    core_config.get_settings.cache_clear()
    try:
        # 1. Upgrade to 0001_initial
        command.upgrade(cfg, "0001_initial")

        engine = create_engine(db_url)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO institutions (id, name, slug, domain, timezone, settings_json, created_at) "
                    "VALUES ('11111111111111111111111111111111', 'T', 't', 't.edu', 'UTC', '{}', "
                    "'2026-12-14T00:00:00Z')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO announcements (id, institution_id, canonical_fingerprint, title, category, "
                    "branches_json, years_json, semesters_json, tags_json, visibility, publication_status, "
                    "created_at, updated_at) "
                    "VALUES ('22222222222222222222222222222222', '11111111111111111111111111111111', 'fp1', "
                    "'GSoC 2027', 'open_source', '[]', '[]', '[]', '[]', 'PERSONAL', 'draft', "
                    "'2026-12-14T00:00:00Z', '2026-12-14T00:00:00Z')"
                )
            )

        # 2. Upgrade to 0002_subcategory -> verifies column added + legacy open_source mapped
        command.upgrade(cfg, "0002_subcategory")
        insp = inspect(engine)
        cand_cols = {c["name"] for c in insp.get_columns("announcement_candidates")}
        ann_cols = {c["name"] for c in insp.get_columns("announcements")}
        assert "subcategory" in cand_cols
        assert "subcategory" in ann_cols

        with engine.connect() as conn:
            row = conn.execute(text("SELECT category, subcategory FROM announcements")).fetchone()
            assert row == ("career_opportunities", "open_source")

        # 3. Downgrade back to 0001_initial -> verifies clean rollback
        command.downgrade(cfg, "0001_initial")
        insp_after = inspect(engine)
        assert "subcategory" not in {c["name"] for c in insp_after.get_columns("announcements")}
        assert "subcategory" not in {c["name"] for c in insp_after.get_columns("announcement_candidates")}
    finally:
        core_config.get_settings.cache_clear()
