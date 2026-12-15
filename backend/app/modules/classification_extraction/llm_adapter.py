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
HUMAN_DATE_RE = re.compile(
    r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s+"
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r",?\s+(20\d{2})\b",
    re.IGNORECASE,
)
DATE_RANGE_RE = re.compile(
    r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s*[–-]\s*(\d{1,2})\s*(?:st|nd|rd|th)?\s+"
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r",?\s+(20\d{2})\b",
    re.IGNORECASE,
)
URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
SECTION_SPLIT_RE = re.compile(r"\n\s*(?:---+|===+|(?=\d+\.\s+[A-Z0-9]))\s*")
FOOTER_CUT_RE = re.compile(
    r"\n\s*(?:WHAT YOU SHOULD DO:|Regards,|From:\s)",
    re.IGNORECASE,
)
EXPLICIT_BRANCH_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("CSE", re.compile(r"\bCSE\b")),
    ("CSE-DS", re.compile(r"\bCSE\s*[–-]\s*(?:DS|Data\s+Science)\b", re.IGNORECASE)),
    ("ECE", re.compile(r"\bECE\b")),
    ("EEE", re.compile(r"\bEEE\b")),
    (
        "IT",
        re.compile(
            r"(?:\b(?:CSE|ECE|B\.?Tech|Branch(?:es)?)(?:\s*[,/&]\s*|\s+and\s+)IT\b"
            r"|\bIT(?:\s*[,/&]\s*|\s+and\s+)(?:CSE|ECE)\b)"
        ),
    ),
    ("ME", re.compile(r"(?:\b(?:CSE|ECE|B\.?Tech|Branch(?:es)?)\s*[,/&]\s*ME\b|\bDepartment\s+of\s+ME\b)")),
    ("CE", re.compile(r"(?:\b(?:CSE|ECE|B\.?Tech|Branch(?:es)?)\s*[,/&]\s*CE\b|\bDepartment\s+of\s+CE\b)")),
    ("B.Tech", re.compile(r"\bB\.?\s*Tech\.?\b", re.IGNORECASE)),
    ("MCA", re.compile(r"\bMCA\b")),
    ("BCA", re.compile(r"\bBCA\b")),
]
SEMESTER_RE = re.compile(r"\b([1-8])(?:st|nd|rd|th)\s+sem(?:ester)?\b", re.IGNORECASE)
ELIGIBILITY_CUE_RE = re.compile(
    r"\b(?:eligib(?:le|ility)|open\s+to|exclusively\s+for|restricted\s+to|only\s+for|"
    r"target\s+audience|mandatory\s+for|applicable\s+(?:to|for)|"
    r"for\s+(?:[A-Za-z0-9.&/-]+\s+){0,5}students)\b",
    re.IGNORECASE,
)
ORGANIZER_LINE_RE = re.compile(
    r"\b(?:organis(?:ed|ing)\s+by|department\s+of|presented\s+by|hosted\s+by)\b",
    re.IGNORECASE,
)
MODE_HYBRID_RE = re.compile(
    r"\b(?:hybrid\s+(?:mode|format|event|participation)|mode\s*:\s*hybrid|"
    r"both\s+online\s+and\s+offline|online\s+and\s+in[- ]person)\b",
    re.IGNORECASE,
)
MODE_OFFLINE_RE = re.compile(
    r"\b(?:offline\s+(?:mode|event|hackathon|workshop)|in[- ]person|campus\s+auditorium|"
    r"central\s+auditorium|seminar\s+hall|venue\s*:)\b",
    re.IGNORECASE,
)
MODE_ONLINE_RE = re.compile(
    r"\b(?:online\s+(?:mode|event|webinar|session|workshop)|virtual\s+(?:mode|event|session)|"
    r"mode\s*:\s*online|via\s+(?:zoom|google\s+meet|microsoft\s+teams))\b",
    re.IGNORECASE,
)
DEADLINE_CUE_RE = re.compile(
    r"\b(?:deadline|last\s+date|closes|apply\s+by|submit\s+by|due\s+(?:on|by)|register\s+by)\b",
    re.IGNORECASE,
)
EVENT_DATE_CUE_RE = re.compile(
    r"\b(?:dates?|event\s+dates?|hackathon\s+dates?|held\s+on|scheduled\s+on)\b",
    re.IGNORECASE,
)

EXTRACTION_SYSTEM_PROMPT = (
    "You are a structured information extractor for college student announcements. "
    "Extract one or more announcements from the redacted email text. "
    "Return ONLY valid JSON matching: "
    '{"announcements":[{"title":"string","description":"string|null","organizer":"string|null",'
    '"category":"student_achievements|hackathons_competitions|internships_placements|career_opportunities|'
    'workshops_events|academic|notices_administration|miscellaneous","subcategory":"string|null",'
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


def classify_category_rule(text: str) -> tuple[AnnouncementCategory, str | None, list[str]]:
    lower = text.lower()
    tags: list[str] = []

    # 1. Student Achievements MUST be checked before hackathons/competitions/internships
    if any(
        k in lower
        for k in [
            "student achievement",
            "proudly congratulates",
            "congratulations",
            "secure 1st place",
            "won 1st",
            "won first",
            "winner of",
            "bagged",
            "runner-up",
            "runners-up",
            "secured rank",
            "secured a paid",
            "qualifies for",
            "awarded",
        ]
    ):
        sub = "internship_offer" if re.search(r"\bintern(ship|s)?\b", lower) else "competition_win"
        return "student_achievements", sub, ["achievement"]

    # 2. Hackathons & Competitions (checked before Workshops & Events so hackathons/competitions aren't shadowed)
    if any(k in lower for k in ["hackathon", "makeathon", "24-hour", "36-hour"]):
        return "hackathons_competitions", "hackathon", ["hackathon"]
    if "ideathon" in lower:
        return "hackathons_competitions", "ideathon", ["ideathon"]
    if "datathon" in lower:
        return "hackathons_competitions", "datathon", ["datathon", "competition"]
    if (
        "machine learning competition" in lower
        or "ai challenge" in lower
        or "ml challenge" in lower
        or ("machine learning" in lower and "competition" in lower)
    ):
        ml_tags = ["machine-learning", "competition"]
        if "artificial intelligence" in lower or " ai " in lower:
            ml_tags.append("ai")
        return "hackathons_competitions", "ml_competition", ml_tags
    if any(
        k in lower
        for k in ["coding competition", "coding contest", "competitive programming", "programming contest"]
    ):
        return "hackathons_competitions", "coding_competition", ["coding", "competition"]
    if "case study" in lower:
        return "hackathons_competitions", "case_study", ["case-study", "competition"]
    has_sports = any(k in lower for k in ["cricket", "apl 5.0", "apl 5.o", "football", "basketball", "badminton"])
    has_comp_intent = any(
        k in lower
        for k in [
            "innovation challenge",
            "technical competition",
            "opportunity to participate",
            "invitation to participate",
        ]
    )
    if not has_sports and (
        "innovation challenge" in lower
        or "technical competition" in lower
        or (("competition" in lower or "contest" in lower) and has_comp_intent)
    ):
        return "hackathons_competitions", "competition", ["competition"]

    # 3. Workshops & Events (expert talks, alumni interactions, post-event recaps, campus sports)
    if any(
        k in lower
        for k in [
            "post event",
            "expert lecture",
            "expert talk",
            "alumni interaction",
            "workshop",
            "bootcamp",
            "hands-on",
            "seminar",
            "webinar",
            "cricket",
            "apl 5.0",
            "apl 5.o",
        ]
    ):
        if "post event" in lower:
            sub = "post_event_recap"
        elif "alumni" in lower:
            sub = "alumni_interaction"
        elif "expert" in lower:
            sub = "expert_talk"
        elif "cricket" in lower or "apl" in lower:
            sub = "campus_sports"
        else:
            sub = "workshop"
        return "workshops_events", sub, [sub]

    # 4. Internships & Placements
    if any(k in lower for k in ["internship", "placement", "off-campus hiring", "summer drive", "hiring"]):
        sub = "internship_drive" if "internship" in lower else "placement_drive"
        return "internships_placements", sub, [sub]

    # 5. Career & Opportunities (Open Source, GSoC, Research, Fellowships, Scholarships)
    career_kws = ["open source", "open-source", "gsoc", "outreachy", "fellowship", "scholarship", "mentorship"]
    if any(k in lower for k in career_kws):
        sub = "open_source" if any(k in lower for k in ["open source", "open-source", "gsoc"]) else "fellowship"
        return "career_opportunities", sub, [sub]

    # 6. Notices & Administration (lost & found, fee receipt, holiday circular)
    if any(k in lower for k in ["lost & found", "found item", "fee receipt", "winter break", "holiday", "circular"]):
        sub = "campus_lost_found" if "found" in lower else "circular"
        return "notices_administration", sub, [sub]

    # 7. Academic (seating plan, exam, timetable, assessment, library)
    if any(k in lower for k in ["seating plan", "exam", "timetable", "assessment", "syllabus", "library", "codeeval"]):
        sub = "seating_plan" if "seating plan" in lower else "academic"
        return "academic", sub, [sub]

    return "miscellaneous", None, tags


def _detect_mode(text: str) -> str | None:
    if MODE_HYBRID_RE.search(text):
        return "hybrid"
    if MODE_OFFLINE_RE.search(text):
        return "offline"
    if MODE_ONLINE_RE.search(text):
        return "online"
    return None


def _extract_explicit_eligibility(text: str, category: str) -> tuple[list[str], list[int]]:
    """Extract branch/semester restrictions ONLY from explicit eligibility lines (never for achievements)."""
    if category == "student_achievements":
        return [], []
    branches: list[str] = []
    semesters: set[int] = set()
    for line in text.splitlines():
        if not ELIGIBILITY_CUE_RE.search(line) or ORGANIZER_LINE_RE.search(line):
            continue
        for name, pat in EXPLICIT_BRANCH_PATTERNS:
            if pat.search(line) and name not in branches:
                branches.append(name)
        for m in SEMESTER_RE.finditer(line):
            semesters.add(int(m.group(1)))
    return branches, sorted(semesters)


def _parse_single_date(segment: str, tz: ZoneInfo) -> tuple[datetime | None, str | None]:
    iso_match = ISO_DATE_RE.search(segment)
    if iso_match:
        raw = iso_match.group(1)
        dt = datetime.strptime(raw, "%Y-%m-%d").replace(hour=0, minute=0, tzinfo=tz)
        return dt, raw

    human_match = HUMAN_DATE_RE.search(segment)
    if human_match:
        day_str, month_str, year_str = human_match.groups()
        raw = human_match.group(0)
        dt = datetime.strptime(f"{int(day_str)} {month_str} {year_str}", "%d %B %Y").replace(
            hour=0, minute=0, tzinfo=tz
        )
        return dt, raw
    return None, None


def _extract_dates_and_deadline(
    text: str, tz_name: str
) -> tuple[datetime | None, datetime | None, datetime | None, str | None]:
    """Extract (start_at, end_at, deadline_at, timing_raw_text) without conflating event dates with deadlines."""
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("UTC")

    start_at: datetime | None = None
    end_at: datetime | None = None
    deadline_at: datetime | None = None
    timing_raw: str | None = None

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # 1. Explicit deadline lines (or label line followed by date on next line)
    for idx, line in enumerate(lines):
        if DEADLINE_CUE_RE.search(line):
            dt, raw = _parse_single_date(line, tz)
            if dt is None and idx + 1 < len(lines):
                dt, raw = _parse_single_date(lines[idx + 1], tz)
            if dt is not None:
                deadline_at = dt
                timing_raw = raw
                break

    # 2. Event date ranges (e.g., "14th–18th December 2026", "5–6 February 2027")
    range_match = DATE_RANGE_RE.search(text)
    if range_match:
        d1, d2, month_str, year_str = range_match.groups()
        start_at = datetime.strptime(f"{int(d1)} {month_str} {year_str}", "%d %B %Y").replace(
            hour=0, minute=0, tzinfo=tz
        )
        end_at = datetime.strptime(f"{int(d2)} {month_str} {year_str}", "%d %B %Y").replace(hour=0, minute=0, tzinfo=tz)
        if timing_raw is None:
            timing_raw = range_match.group(0)

    # 3. Single event date line (only if start_at not already set by range)
    if start_at is None:
        for line in lines:
            if EVENT_DATE_CUE_RE.search(line) and not DEADLINE_CUE_RE.search(line):
                dt, raw = _parse_single_date(line, tz)
                if dt is not None:
                    start_at = dt
                    if timing_raw is None:
                        timing_raw = raw
                    break

    return start_at, end_at, deadline_at, timing_raw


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
        substantial = [s for s in raw_sections if len(s) > 30]
        # Only split into multiple announcements if at least 2 sections contain their own URL
        sections_with_urls = [s for s in substantial if URL_RE.search(s)]
        if len(sections_with_urls) >= 2:
            sections = [FOOTER_CUT_RE.split(s, maxsplit=1)[0].strip() for s in sections_with_urls]
        else:
            sections = [redacted_text.strip() or subject]

        parent_cat, parent_sub, parent_tags = classify_category_rule(subject)
        items: list[ExtractedAnnouncementItem] = []
        seen_urls: set[str] = set()

        for idx, section in enumerate(sections):
            first_line = section.splitlines()[0].strip() if section.splitlines() else subject
            if len(sections) == 1:
                title = subject.strip()
            else:
                # Strip leading "1. " numbering from digest item titles
                title = re.sub(r"^\d+\.\s+", "", first_line).strip()[:280]
            if not title:
                title = f"{subject.strip()} ({idx + 1})"

            combined = f"{title}\n{section}"
            category, subcategory, extra_tags = classify_category_rule(combined)
            if len(sections) > 1 and category == "miscellaneous" and parent_cat != "miscellaneous":
                category, subcategory, extra_tags = parent_cat, parent_sub, parent_tags

            section_urls = URL_RE.findall(section)
            reg_url = section_urls[0] if section_urls else (urls[0] if len(sections) == 1 and urls else None)
            if len(sections) > 1 and reg_url:
                norm_url = reg_url.rstrip("/").lower()
                if norm_url in seen_urls:
                    continue
                seen_urls.add(norm_url)

            start_at, end_at, deadline_at, timing_raw = _extract_dates_and_deadline(section, institution_timezone)
            mode = _detect_mode(section)

            branches, semesters = _extract_explicit_eligibility(section, category)

            items.append(
                ExtractedAnnouncementItem(
                    title=title[:300],
                    description=section[:2000],
                    organizer=sender_name,
                    category=category,
                    subcategory=subcategory,
                    registration_url=reg_url,
                    start_at=start_at,
                    end_at=end_at,
                    deadline_at=deadline_at,
                    timing_raw_text=timing_raw,
                    mode=mode,  # type: ignore[arg-type]
                    branches=branches,
                    semesters=semesters,
                    tags=extra_tags,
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
