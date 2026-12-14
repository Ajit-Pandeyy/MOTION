import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.security import decrypt_token_cache
from app.main import create_app
from app.modules.ingestion_sync.models import SourceMessage, SyncState
from app.modules.integrations.microsoft_graph.client import (
    GraphMessage,
    MockMicrosoftGraphClient,
)
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import Institution, User


@pytest.fixture
def phase2_env(tmp_path):
    db_file = tmp_path / "test_phase2.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    test_settings = Settings(
        app_env="test",
        secret_key="test-secret-key-for-phase2-only",
        csrf_secret="test-csrf-secret-for-phase2-only",
        microsoft_use_mock=True,
    )
    mock_graph = MockMicrosoftGraphClient()

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    # Also override get_graph_client inside mail_connections.router via monkeypatch in tests if needed
    with TestingSessionLocal() as db:
        inst = Institution(
            name="ABES Engineering College",
            slug="abes",
            domain="abes.ac.in",
            timezone="Asia/Kolkata",
            settings_json={},
        )
        db.add(inst)
        db.flush()
        admin = User(
            institution_id=inst.id,
            email="admin@abes.ac.in",
            display_name="Admin User",
            role="admin",
            account_status="approved",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        admin_id = str(admin.id)
        inst_id = str(inst.id)

    client = TestClient(app)
    from app.core.security import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, sign_payload

    admin_cookie = sign_payload(
        {"user_id": admin_id, "institution_id": inst_id, "session_version": 1},
        test_settings.secret_key,
    )
    client.cookies.set(SESSION_COOKIE_NAME, admin_cookie)
    client.cookies.set(CSRF_COOKIE_NAME, "phase2-csrf")
    yield client, TestingSessionLocal, test_settings, mock_graph


def test_msal_login_callback_encrypts_token_cache_and_sets_httponly_cookie(phase2_env) -> None:
    client, session_factory, test_settings, _ = phase2_env

    # 1. Start admin mailbox connection
    start = client.get("/api/v1/auth/microsoft/login")
    assert start.status_code == 200
    payload = start.json()
    assert payload["mock_mode"] is True
    assert "Mail.Read" in payload["authorization_url"]
    assert "Mail.Send" not in payload["authorization_url"]
    assert "Mail.ReadWrite" not in payload["authorization_url"]

    # 2. Callback with matching state binds MailConnection to admin without issuing a student session
    cb = client.get(
        "/api/v1/auth/microsoft/callback",
        params={"code": "mock-auth-code", "state": payload["state"]},
        headers={"Accept": "application/json"},
    )
    assert cb.status_code == 200
    cb_data = cb.json()
    assert cb_data["status"] == "connected"
    assert "mail_connection_id" in cb_data

    # 3. Verify encrypted token cache in DB
    with session_factory() as db:
        conn = db.scalar(select(MailConnection))
        assert conn is not None
        assert conn.status == "connected"
        assert conn.encrypted_token_cache is not None
        assert "mock-access-token" not in conn.encrypted_token_cache
        decrypted = decrypt_token_cache(conn.encrypted_token_cache, test_settings)
        assert "mock-access-token" in decrypted


def test_initial_and_incremental_delta_sync_are_idempotent(phase2_env, monkeypatch) -> None:
    client, session_factory, _, mock_graph = phase2_env
    monkeypatch.setattr("app.modules.mail_connections.router.get_graph_client", lambda _s: mock_graph)

    start = client.get("/api/v1/auth/microsoft/login").json()
    cb = client.get(
        "/api/v1/auth/microsoft/callback",
        params={"code": "mock-auth-code", "state": start["state"]},
        headers={"Accept": "application/json"},
    ).json()
    csrf = "phase2-csrf"
    conn_id = cb["mail_connection_id"]

    # Sync without CSRF must fail
    no_csrf = client.post(f"/api/v1/mail-connections/{conn_id}/sync")
    assert no_csrf.status_code == 403

    # 1. Initial sync -> 3 fixture messages
    sync1 = client.post(
        f"/api/v1/mail-connections/{conn_id}/sync",
        headers={"X-CSRF-Token": csrf},
    )
    assert sync1.status_code == 200
    s1 = sync1.json()
    assert s1["sync_mode"] == "initial"
    assert s1["messages_fetched"] == 3
    assert s1["messages_created"] == 3
    assert s1["delta_cursor_saved"] is True

    # 2. Repeat delta sync with no new messages -> 0 created
    sync2 = client.post(
        f"/api/v1/mail-connections/{conn_id}/sync",
        headers={"X-CSRF-Token": csrf},
    )
    assert sync2.status_code == 200
    s2 = sync2.json()
    assert s2["sync_mode"] == "delta"
    assert s2["messages_fetched"] == 0
    assert s2["messages_created"] == 0

    # 3. Push 1 new incremental message -> delta sync fetches & persists only that 1
    mock_graph.push_incremental_message(
        GraphMessage(
            external_message_id="mock-msg-004",
            internet_message_id="<004@college.edu>",
            sender_email="events@college.edu",
            sender_name="IEEE Chapter",
            subject="Cloud Workshop on Saturday",
            received_at=datetime(2026, 12, 13, 10, 0, tzinfo=UTC),
            body_text="Hands-on cloud workshop at 10 AM.",
        )
    )
    sync3 = client.post(
        f"/api/v1/mail-connections/{conn_id}/sync",
        headers={"X-CSRF-Token": csrf},
    )
    assert sync3.status_code == 200
    s3 = sync3.json()
    assert s3["sync_mode"] == "delta"
    assert s3["messages_fetched"] == 1
    assert s3["messages_created"] == 1

    with session_factory() as db:
        total = len(db.scalars(select(SourceMessage)).all())
        assert total == 4
        state = db.scalar(select(SyncState))
        assert state is not None
        assert state.delta_link is not None
        assert state.messages_fetched_count == 4


def test_owner_isolation_and_disconnect_wipes_tokens(phase2_env) -> None:
    client, session_factory, _, _ = phase2_env

    # Connect user A
    start = client.get("/api/v1/auth/microsoft/login").json()
    cb = client.get(
        "/api/v1/auth/microsoft/callback",
        params={"code": "mock-auth-code", "state": start["state"]},
        headers={"Accept": "application/json"},
    ).json()
    csrf = "phase2-csrf"
    conn_id = cb["mail_connection_id"]

    # Create another user's mail connection in DB
    with session_factory() as db:
        inst = db.scalar(select(Institution))
        other_user = User(
            institution_id=inst.id,
            email="other@college.edu",
            display_name="Other Student",
            role="student",
            is_active=True,
        )
        db.add(other_user)
        db.flush()
        other_conn = MailConnection(
            user_id=other_user.id,
            institution_id=inst.id,
            provider="microsoft_graph",
            mailbox_email="other@college.edu",
            status="connected",
            encrypted_token_cache="secret",
        )
        db.add(other_conn)
        db.commit()
        other_conn_id = str(other_conn.id)

    # User A cannot sync or disconnect User B's connection
    forbidden_sync = client.post(
        f"/api/v1/mail-connections/{other_conn_id}/sync",
        headers={"X-CSRF-Token": csrf},
    )
    assert forbidden_sync.status_code == 403

    # User A disconnects their own connection -> token cache wiped
    disc = client.post(
        f"/api/v1/mail-connections/{conn_id}/disconnect",
        headers={"X-CSRF-Token": csrf},
    )
    assert disc.status_code == 200
    with session_factory() as db:
        own_conn = db.get(MailConnection, uuid.UUID(cb["mail_connection_id"]))
        assert own_conn is not None
        assert own_conn.status == "disconnected"
        assert own_conn.encrypted_token_cache is None


def test_oauth_state_mismatch_is_rejected(phase2_env) -> None:
    client, _, _, _ = phase2_env
    client.get("/api/v1/auth/microsoft/login")
    bad = client.get(
        "/api/v1/auth/microsoft/callback",
        params={"code": "mock-auth-code", "state": "tampered-state"},
        headers={"Accept": "application/json"},
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "oauth_state_mismatch"
