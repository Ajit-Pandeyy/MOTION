import json
from datetime import UTC, datetime

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.database import Base
from app.modules.classification_extraction.llm_adapter import (
    DeterministicFallbackExtractor,
    HttpLLMAdapter,
    MockLLMAdapter,
    get_llm_adapter,
)
from app.modules.classification_extraction.pipeline import IntelligencePipelineService
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import Institution, User


def test_http_llm_adapter_openai_request_and_parsing() -> None:
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "announcements": [
                                        {
                                            "title": "AI Hackathon 2026",
                                            "category": "hackathons_competitions",
                                            "mode": "offline",
                                            "branches": ["CSE"],
                                            "confidence": 0.92,
                                        }
                                    ]
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 120, "completion_tokens": 45},
            },
        )

    adapter = HttpLLMAdapter(
        provider="openai",
        api_key="test-key",
        model_name="gpt-4o-mini",
        transport=httpx.MockTransport(handler),
    )
    res = adapter.extract(
        subject="AI Hackathon",
        redacted_text="Join AI Hackathon for CSE students.",
        sender_name="ACM",
        urls=["https://acm.college.edu/hack"],
        institution_timezone="Asia/Kolkata",
    )
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["auth"] == "Bearer test-key"
    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert res.provider == "openai"
    assert res.token_input_count == 120
    assert res.token_output_count == 45
    assert len(res.output.announcements) == 1
    assert res.output.announcements[0].title == "AI Hackathon 2026"


def test_http_llm_adapter_gemini_parsing() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "x-goog-api-key" in request.headers
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "announcements": [
                                                {
                                                    "title": "Summer Research Internship",
                                                    "category": "internships_placements",
                                                    "confidence": 0.88,
                                                }
                                            ]
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ],
                "usageMetadata": {"promptTokenCount": 90, "candidatesTokenCount": 30},
            },
        )

    adapter = HttpLLMAdapter(
        provider="gemini",
        api_key="gemini-key",
        model_name="gemini-2.5-flash",
        transport=httpx.MockTransport(handler),
    )
    res = adapter.extract("Internship", "Apply for summer internship.", "TPO", [], "Asia/Kolkata")
    assert res.provider == "gemini"
    assert res.output.announcements[0].category == "internships_placements"


def test_http_llm_adapter_falls_back_on_malformed_json_and_timeouts() -> None:
    # 1. Malformed JSON -> deterministic fallback
    malformed = HttpLLMAdapter(
        provider="openai",
        api_key="k",
        model_name="m",
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"choices": [{"message": {"content": "not-json"}}]})
        ),
    )
    res1 = malformed.extract("Winter Hack", "24-hour hackathon offline.", "ACM", [], "Asia/Kolkata")
    assert res1.provider == "deterministic"
    assert res1.output.announcements[0].category == "hackathons_competitions"

    # 2. Timeout with retries -> deterministic fallback
    attempts = {"count": 0}

    def timeout_handler(req: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        raise httpx.ReadTimeout("timed out", request=req)

    timed_out = HttpLLMAdapter(
        provider="openai",
        api_key="k",
        model_name="m",
        max_retries=2,
        transport=httpx.MockTransport(timeout_handler),
    )
    res2 = timed_out.extract("Winter Hack", "24-hour hackathon offline.", "ACM", [], "Asia/Kolkata")
    assert attempts["count"] == 3
    assert res2.provider == "deterministic"

    # 3. 503 provider error -> bounded retries then fallback
    err_attempts = {"count": 0}

    def err_handler(_req: httpx.Request) -> httpx.Response:
        err_attempts["count"] += 1
        return httpx.Response(503, json={"error": "overloaded"})

    errored = HttpLLMAdapter(
        provider="openai",
        api_key="k",
        model_name="m",
        max_retries=1,
        transport=httpx.MockTransport(err_handler),
    )
    res3 = errored.extract("Workshop", "Hands-on cloud workshop.", "IEEE", [], "Asia/Kolkata")
    assert err_attempts["count"] == 2
    assert res3.provider == "deterministic"


def test_provider_selection_factory() -> None:
    assert isinstance(get_llm_adapter(Settings(llm_provider="none")), DeterministicFallbackExtractor)
    assert isinstance(get_llm_adapter(Settings(llm_provider="mock")), MockLLMAdapter)
    assert isinstance(
        get_llm_adapter(Settings(llm_provider="openai", llm_api_key="sk-test")),
        HttpLLMAdapter,
    )
    # Missing API key safely falls back to deterministic
    assert isinstance(
        get_llm_adapter(Settings(llm_provider="openai", llm_api_key="")),
        DeterministicFallbackExtractor,
    )


def test_pipeline_redacts_pii_before_llm_sees_text(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'spy.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    seen_texts: list[str] = []

    class SpyAdapter:
        def extract(self, subject, redacted_text, sender_name, urls, institution_timezone):
            seen_texts.append(redacted_text)
            return MockLLMAdapter().extract(subject, redacted_text, sender_name, urls, institution_timezone)

    with SessionLocal() as db:
        inst = Institution(name="T", slug="t", domain="college.edu", timezone="Asia/Kolkata", settings_json={})
        db.add(inst)
        db.flush()
        user = User(institution_id=inst.id, email="s@college.edu", display_name="S", role="student", is_active=True)
        db.add(user)
        db.flush()
        conn = MailConnection(
            user_id=user.id,
            institution_id=inst.id,
            provider="microsoft_graph",
            mailbox_email="s@college.edu",
            status="connected",
        )
        db.add(conn)
        db.flush()
        msg = SourceMessage(
            institution_id=inst.id,
            owner_user_id=user.id,
            mail_connection_id=conn.id,
            external_message_id="spy-1",
            sender_email="tpo@college.edu",
            subject="Internship Drive",
            received_at=datetime.now(UTC),
            raw_body_text="Contact alice.personal@gmail.com or +91 9988776655, Roll No: BT22CSE007 to register.",
            extracted_urls_json=[],
        )
        db.add(msg)
        db.commit()

        IntelligencePipelineService(llm_adapter=SpyAdapter()).process_source_message(db, msg.id)

    assert len(seen_texts) == 1
    assert "alice.personal@gmail.com" not in seen_texts[0]
    assert "9988776655" not in seen_texts[0]
    assert "BT22CSE007" not in seen_texts[0]
