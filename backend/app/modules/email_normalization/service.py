import hashlib
import html
import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
BLOCK_TAG_RE = re.compile(r"</?(p|div|br|li|tr|h[1-6]|section|article)\b[^>]*>", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
WHITESPACE_RE = re.compile(r"[ \t]+")
MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
FWD_SUBJECT_PREFIX_RE = re.compile(r"^(?:(?:fwd?|re)\s*:\s*)+", re.IGNORECASE)
FWD_HEADER_LINE_RE = re.compile(
    r"^(?:-{5,}\s*forwarded message\s*-{5,}|from:|sent:|to:|cc:|subject:|date:).*$",
    re.IGNORECASE | re.MULTILINE,
)

TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid"}


@dataclass(frozen=True)
class NormalizedEmail:
    normalized_text: str
    extracted_urls: list[str]
    content_fingerprint: str


def canonicalize_url(raw_url: str) -> str:
    cleaned = raw_url.rstrip(".,;:!?)")
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return cleaned
    query_pairs = [(k, v) for k, v in parse_qsl(parsed.query) if k.lower() not in TRACKING_PARAMS]
    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path.rstrip("/") or "/",
            "",
            urlencode(query_pairs),
            "",
        )
    )


def normalize_email(raw_body: str | None, subject: str = "") -> NormalizedEmail:
    clean_subject = subject.replace("\x00", "").strip()
    text = (raw_body or "").replace("\x00", "")
    text = SCRIPT_STYLE_RE.sub(" ", text)
    text = BLOCK_TAG_RE.sub("\n", text)
    text = TAG_RE.sub(" ", text)
    text = html.unescape(text)

    lines = [WHITESPACE_RE.sub(" ", line).strip() for line in text.splitlines()]
    normalized_text = MULTI_NEWLINE_RE.sub("\n\n", "\n".join(lines)).strip()

    seen_urls: set[str] = set()
    extracted_urls: list[str] = []
    for match in URL_RE.findall(normalized_text):
        canon = canonicalize_url(match)
        if canon not in seen_urls:
            seen_urls.add(canon)
            extracted_urls.append(canon)

    fp_subject = FWD_SUBJECT_PREFIX_RE.sub("", clean_subject).strip().lower()
    fp_body = FWD_HEADER_LINE_RE.sub("", normalized_text)
    fp_body = MULTI_NEWLINE_RE.sub("\n\n", fp_body).strip().lower()
    fp_basis = f"{fp_subject}\n{fp_body}"
    content_fingerprint = hashlib.sha256(fp_basis.encode("utf-8")).hexdigest()

    return NormalizedEmail(
        normalized_text=normalized_text,
        extracted_urls=extracted_urls,
        content_fingerprint=content_fingerprint,
    )
