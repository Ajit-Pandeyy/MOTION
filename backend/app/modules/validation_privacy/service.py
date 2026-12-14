import re
from dataclasses import dataclass
from urllib.parse import urlparse

from app.modules.classification_extraction.schemas import ExtractedAnnouncementItem

EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
PHONE_RE = re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}\b|\+\d{1,3}[\s-]?\d{3,5}[\s-]?\d{5,7}\b")
ROLL_RE = re.compile(
    r"\b(?:roll\s*(?:no|number)?|reg(?:istration)?\s*id)[:\s#-]*[A-Z0-9-]{5,16}\b|\b2\d{11,13}\b",
    re.IGNORECASE,
)

PUBLIC_ORGANIZER_CUE_RE = re.compile(
    r"(?:for\s+event[- ]related\s+queries|feel\s+free\s+to\s+contact|organis(?:ing|er)\s+team|"
    r"helpline|lost\s*&\s*found\s+department|office:\s*\+?\d)",
    re.IGNORECASE,
)

PERSONAL_NOTICE_KEYWORDS = [
    "personal notice",
    "library book",
    "overdue",
    "your borrowed",
    "fee receipt",
    "your grade",
    "attendance warning",
    "disciplinary",
    "hostel room allotment",
    "dear student,",
]


@dataclass(frozen=True)
class PrivacyValidationResult:
    item: ExtractedAnnouncementItem
    privacy_flags: list[str]
    review_status: str  # private_only | pending
    recommended_visibility: str  # PERSONAL (always PERSONAL in personal pilot)


def redact_pii(text: str, is_personal_notice: bool = False) -> tuple[str, list[str]]:
    """Deterministically redact personal identifiers before any external LLM call.

    Public organizer contact details published for event queries are preserved
    in non-personal announcements, while student IDs and personal contacts are redacted.
    """
    flags: set[str] = set()
    lines = text.splitlines()
    out_lines: list[str] = []
    public_contact_window = 0

    for line in lines:
        if not is_personal_notice and PUBLIC_ORGANIZER_CUE_RE.search(line):
            public_contact_window = 8
        elif public_contact_window > 0 and not line.strip():
            # Keep window open across blank lines between organizer names/numbers
            pass
        elif public_contact_window > 0:
            public_contact_window -= 1

        processed = line

        if ROLL_RE.search(processed):
            processed = ROLL_RE.sub("[REDACTED_ID]", processed)
            flags.add("pii_student_id_redacted")

        in_public_contact = not is_personal_notice and public_contact_window > 0
        if EMAIL_RE.search(processed):
            if in_public_contact:
                flags.add("public_organizer_contact_preserved")
            else:
                processed = EMAIL_RE.sub("[REDACTED_EMAIL]", processed)
                flags.add("pii_email_redacted")

        if PHONE_RE.search(processed):
            if in_public_contact:
                flags.add("public_organizer_contact_preserved")
            else:
                processed = PHONE_RE.sub("[REDACTED_PHONE]", processed)
                flags.add("pii_phone_redacted")

        out_lines.append(processed)

    return "\n".join(out_lines), sorted(flags)


def is_valid_http_url(url: str | None) -> bool:
    if not url:
        return False
    parsed = urlparse(url)
    return parsed.scheme.lower() in {"http", "https"} and bool(parsed.netloc)


def validate_and_apply_privacy(
    item: ExtractedAnnouncementItem,
    source_subject: str,
    pii_flags: list[str],
    allow_shared_moderation: bool = False,
) -> PrivacyValidationResult:
    """Validate extracted fields without inventing missing data, and enforce privacy rules."""
    flags = list(pii_flags)
    combined_lower = f"{source_subject}\n{item.title}\n{item.description or ''}".lower()

    valid_url = item.registration_url if is_valid_http_url(item.registration_url) else None
    if item.registration_url and not valid_url:
        flags.append("invalid_registration_url_dropped")

    cleaned_item = item.model_copy(update={"registration_url": valid_url})

    is_personal_notice = any(kw in combined_lower for kw in PERSONAL_NOTICE_KEYWORDS)
    if is_personal_notice:
        flags.append("personal_notice_detected")

    # Non-negotiable rule: personal notices stay private_only / PERSONAL.
    # Official announcements require human moderation before shared publication.
    if is_personal_notice or not allow_shared_moderation:
        return PrivacyValidationResult(
            item=cleaned_item,
            privacy_flags=flags,
            review_status="private_only",
            recommended_visibility="PERSONAL",
        )

    return PrivacyValidationResult(
        item=cleaned_item,
        privacy_flags=flags,
        review_status="pending",
        recommended_visibility="PERSONAL",
    )
