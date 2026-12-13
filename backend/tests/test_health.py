from fastapi.testclient import TestClient

from app.db.base import Base


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["app"] == "MOTION"


def test_readiness_endpoint_reports_database_status(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("app.main.check_database_connection", lambda: True)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}

    monkeypatch.setattr("app.main.check_database_connection", lambda: False)
    degraded = client.get("/api/v1/health/ready")
    assert degraded.status_code == 503
    assert degraded.json() == {"status": "degraded", "database": "unavailable"}


def test_metadata_contains_all_14_core_tables() -> None:
    expected_tables = {
        "institutions",
        "users",
        "user_profiles",
        "mail_connections",
        "sync_states",
        "source_messages",
        "extraction_runs",
        "announcement_candidates",
        "announcements",
        "announcement_sources",
        "bookmarks",
        "jobs",
        "moderation_events",
        "audit_logs",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))
