import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from zoneinfo import ZoneInfo

from app.core.config import Settings
from app.modules.classification_extraction.schemas import (
    AnnouncementCategory,
    ExtractedAnnouncementItem,
    ExtractionOutput,
)

ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
SECTION_SPLIT_RE = re.compile(r"\n\s*(?:---+|===+|\d+\.\s+(?=[A-Z]))\s*")
BRANCH_KEYWORDS = ["CSE", "ECE", "EEE", "ME", "CE", "IT", "AI", "DS", "B.Tech"]
SEMESTER_RE = re.compile(r"\b([1-8])(?:st|nd|rd|th)\s+sem(?:ester)?\b", re.IGNORECASE)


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
    """Zero-cost deterministic extractor used when no LLM API key is configured."""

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

        # Only split into multiple announcements if each section is substantial (> 30 chars)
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


def get_llm_adapter(settings: Settings) -> LLMAdapterProtocol:
    provider = settings.llm_provider.strip().lower()
    if provider == "mock":
        return MockLLMAdapter(model_name=settings.llm_model or "mock-structured-v1")
    # Without a configured live API key, always use deterministic fallback safely.
    if not settings.llm_api_key or provider in {"", "none", "deterministic"}:
        return DeterministicFallbackExtractor()
    return DeterministicFallbackExtractor()
