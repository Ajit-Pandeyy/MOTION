import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from zoneinfo import ZoneInfo

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.modules.classification_extraction.schemas import (
    AnnouncementCategory,
    ExtractedAnnouncementItem,
    ExtractionOutput,
)

logger = logging.getLogger("motion.llm_adapter")

ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
SECTION_SPLIT_RE = re.compile(r"\n\s*(?:---+|===+|\d+\.\s+(?=[A-Z]))\s*")
BRANCH_KEYWORDS = ["CSE", "ECE", "EEE", "ME", "CE", "IT", "AI", "DS", "B.Tech"]
SEMESTER_RE = re.compile(r"\b([1-8])(?:st|nd|rd|th)\s+sem(?:ester)?\b", re.IGNORECASE)

EXTRACTION_SYSTEM_PROMPT = (
    "You are a structured information extractor for college student announcements. "
    "Extract one or more announcements from the redacted email text. "
    "Return ONLY valid JSON matching: "
    '{"announcements":[{"title":"string","description":"string|null","organizer":"string|null",'
    '"category":"hackathon|internship|open_source|event|workshop|academic|administrative|achievement|other",'
    '"registration_url":"string|null","start_at":"ISO8601|null","end_at":"ISO8601|null",'
    '"deadline_at":"ISO8601|null","timing_raw_text":"string|null","location":"string|null",'
    '"mode":"online|offline|hybrid|null","eligibility_text":"string|null",'
    '"branches":["string"],"years":[int],"semesters":[int],"tags":["string"],"confidence":0.0}]}. '
    "Never invent missing dates, URLs, or eligibility."
)


@dataclass(frozen=True)
class ExtractionAdapterResult:
    output: ExtractionOutput
    provider: str
    model_name: str | None
    token_input_count: int
    token_output_count: int
    estimated_cost_usd: float


class LLMAdapterProtocol(Protocol):
    def extract(
        self,
        subject: str,
        redacted_text: str,
        sender_name: str | None,
        urls: list[str],
        institution_timezone: str,
    ) -> ExtractionAdapterResult: ...


def classify_category_rule(text: str) -> AnnouncementCategory:
    lower = text.lower()
    if any(k in lower for k in ["hackathon", "hack ", "24-hour", "ideathon"]):
        return "hackathon"
    if any(k in lower for k in ["internship", "placement", "tpo", "stipend", "summer drive"]):
        return "internship"
    if any(k in lower for k in ["open source", "open-source", "gsoc", "outreachy", "hacktoberfest"]):
        return "open_source"
    if any(k in lower for k in ["workshop", "bootcamp", "hands-on"]):
        return "workshop"
    if any(k in lower for k in ["seminar", "talk", "webinar", "symposium", "meetup"]):
        return "event"
    if any(k in lower for k in ["exam", "timetable", "semester", "syllabus", "course", "library"]):
        return "academic"
    if any(k in lower for k in ["fee", "hostel", "id card", "administrative", "circular"]):
        return "administrative"
    if any(k in lower for k in ["congratulations", "winner", "achievement", "awarded", "ranked"]):
        return "achievement"
    return "other"


def _detect_mode(text: str) -> str | None:
    lower = text.lower()
    if "hybrid" in lower:
        return "hybrid"
    if "offline" in lower or "auditorium" in lower or "in-person" in lower:
        return "offline"
    if "online" in lower or "virtual" in lower or "zoom" in lower or "teams" in lower:
        return "online"
    return None


def _extract_deadline(text: str, tz_name: str) -> tuple[datetime | None, str | None]:
    match = ISO_DATE_RE.search(text)
    if not match:
        return None, None
    raw = match.group(1)
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("UTC")
    dt = datetime.strptime(raw, "%Y-%m-%d").replace(hour=23, minute=59, tzinfo=tz)
    return dt, raw


class DeterministicFallbackExtractor:
    """Zero-cost deterministic extractor used when no LLM API key is configured or on fallback."""

    def extract(
        self,
        subject: str,
        redacted_text: str,
        sender_name: str | None,
        urls: list[str],
        institution_timezone: str,
    ) -> ExtractionAdapterResult:
        raw_sections = [s.strip() for s in SECTION_SPLIT_RE.split(redacted_text) if s.strip()]
        if not raw_sections:
            raw_sections = [redacted_text.strip() or subject]

        sections = [s for s in raw_sections if len(s) > 30]
        if not sections:
            sections = [redacted_text.strip() or subject]

        items: list[ExtractedAnnouncementItem] = []
        for idx, section in enumerate(sections):
            first_line = section.splitlines()[0].strip() if section.splitlines() else subject
            title = subject.strip() if len(sections) == 1 else first_line[:280]
            if not title:
                title = f"{subject.strip()} ({idx + 1})"

            combined = f"{title}\n{section}"
            category = classify_category_rule(combined)
            section_urls = URL_RE.findall(section)
            reg_url = section_urls[0] if section_urls else (urls[0] if len(sections) == 1 and urls else None)
            deadline_at, timing_raw = _extract_deadline(section, institution_timezone)
            mode = _detect_mode(section)

            branches = [b for b in BRANCH_KEYWORDS if re.search(rf"\b{re.escape(b)}\b", section, re.IGNORECASE)]
            semesters = sorted({int(m.group(1)) for m in SEMESTER_RE.finditer(section)})

            items.append(
                ExtractedAnnouncementItem(
                    title=title[:300],
                    description=section[:2000],
                    organizer=sender_name,
                    category=category,
                    registration_url=reg_url,
                    deadline_at=deadline_at,
                    timing_raw_text=timing_raw,
                    mode=mode,  # type: ignore[arg-type]
                    branches=branches,
                    semesters=semesters,
                    tags=[category] if category != "other" else [],
                    confidence=0.72,
                )
            )

        return ExtractionAdapterResult(
            output=ExtractionOutput(announcements=items),
            provider="deterministic",
            model_name="rule-v1",
            token_input_count=0,
            token_output_count=0,
            estimated_cost_usd=0.0,
        )


class MockLLMAdapter:
    """Mock LLM adapter simulating structured extraction + token/cost accounting."""

    def __init__(self, model_name: str = "mock-structured-v1") -> None:
        self._model_name = model_name
        self._fallback = DeterministicFallbackExtractor()

    def extract(
        self,
        subject: str,
        redacted_text: str,
        sender_name: str | None,
        urls: list[str],
        institution_timezone: str,
    ) -> ExtractionAdapterResult:
        base = self._fallback.extract(
            subject=subject,
            redacted_text=redacted_text,
            sender_name=sender_name,
            urls=urls,
            institution_timezone=institution_timezone,
        )
        input_tokens = max(50, len(redacted_text.split()) * 2)
        output_tokens = max(40, len(base.output.announcements) * 65)
        cost = round((input_tokens * 0.000001) + (output_tokens * 0.000002), 6)
        return ExtractionAdapterResult(
            output=base.output,
            provider="mock_llm",
            model_name=self._model_name,
            token_input_count=input_tokens,
            token_output_count=output_tokens,
            estimated_cost_usd=cost,
        )


class HttpLLMAdapter:
    """Provider-independent HTTP LLM adapter with structured JSON validation, retries & deterministic fallback."""

    def __init__(
        self,
        provider: str,
        api_key: str,
        model_name: str,
        base_url: str = "",
        timeout_seconds: float = 20.0,
        max_retries: int = 2,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._provider = provider.strip().lower()
        self._api_key = api_key
        self._model_name = model_name
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._transport = transport
        self._fallback = DeterministicFallbackExtractor()

    def _build_request(
        self,
        subject: str,
        redacted_text: str,
        sender_name: str | None,
        urls: list[str],
        institution_timezone: str,
    ) -> tuple[str, dict[str, str], dict]:
        user_content = json.dumps(
            {
                "subject": subject,
                "sender_name": sender_name,
                "institution_timezone": institution_timezone,
                "urls": urls,
                "redacted_body": redacted_text,
            }
        )

        if self._provider == "gemini":
            base = self._base_url or "https://generativelanguage.googleapis.com/v1beta"
            url = f"{base}/models/{self._model_name}:generateContent"
            headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}
            payload = {
                "systemInstruction": {"parts": [{"text": EXTRACTION_SYSTEM_PROMPT}]},
                "contents": [{"role": "user", "parts": [{"text": user_content}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0},
            }
            return url, headers, payload

        # Default: OpenAI / OpenAI-compatible Chat Completions JSON mode
        base = self._base_url or "https://api.openai.com/v1"
        url = f"{base}/chat/completions"
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self._model_name,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
        }
        return url, headers, payload

    def _parse_response(self, data: dict) -> tuple[ExtractionOutput, int, int]:
        if self._provider == "gemini":
            candidates = data.get("candidates") or []
            raw_text = candidates[0]["content"]["parts"][0]["text"]
            usage = data.get("usageMetadata") or {}
            in_tok = int(usage.get("promptTokenCount", 0))
            out_tok = int(usage.get("candidatesTokenCount", 0))
        else:
            choices = data.get("choices") or []
            raw_text = choices[0]["message"]["content"]
            usage = data.get("usage") or {}
            in_tok = int(usage.get("prompt_tokens", 0))
            out_tok = int(usage.get("completion_tokens", 0))

        parsed = ExtractionOutput.model_validate_json(raw_text)
        return parsed, in_tok, out_tok

    def extract(
        self,
        subject: str,
        redacted_text: str,
        sender_name: str | None,
        urls: list[str],
        institution_timezone: str,
    ) -> ExtractionAdapterResult:
        url, headers, payload = self._build_request(
            subject=subject,
            redacted_text=redacted_text,
            sender_name=sender_name,
            urls=urls,
            institution_timezone=institution_timezone,
        )

        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                    resp = client.post(url, headers=headers, json=payload)

                if resp.status_code in {429, 500, 502, 503, 504}:
                    raise httpx.HTTPStatusError(
                        f"Transient provider status {resp.status_code}",
                        request=resp.request,
                        response=resp,
                    )
                resp.raise_for_status()
                output, in_tok, out_tok = self._parse_response(resp.json())
                cost = round((in_tok * 0.000001) + (out_tok * 0.000002), 6)
                return ExtractionAdapterResult(
                    output=output,
                    provider=self._provider,
                    model_name=self._model_name,
                    token_input_count=in_tok,
                    token_output_count=out_tok,
                    estimated_cost_usd=cost,
                )
            except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.RequestError) as exc:
                last_error = exc
                if attempt < self._max_retries:
                    time.sleep(0.05 * (2**attempt))
            except (KeyError, IndexError, TypeError, json.JSONDecodeError, ValidationError) as exc:
                last_error = exc
                break

        logger.warning(
            "Live LLM extraction failed; using deterministic fallback",
            extra={"provider": self._provider, "error": str(last_error)},
        )
        return self._fallback.extract(
            subject=subject,
            redacted_text=redacted_text,
            sender_name=sender_name,
            urls=urls,
            institution_timezone=institution_timezone,
        )


def get_llm_adapter(settings: Settings) -> LLMAdapterProtocol:
    provider = settings.llm_provider.strip().lower()
    if provider == "mock":
        return MockLLMAdapter(model_name=settings.llm_model or "mock-structured-v1")
    if provider in {"openai", "openai_compatible", "gemini"} and settings.llm_api_key.strip():
        default_model = "gemini-2.5-flash" if provider == "gemini" else "gpt-4o-mini"
        return HttpLLMAdapter(
            provider=provider,
            api_key=settings.llm_api_key.strip(),
            model_name=settings.llm_model.strip() or default_model,
            base_url=settings.llm_base_url.strip(),
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    return DeterministicFallbackExtractor()
