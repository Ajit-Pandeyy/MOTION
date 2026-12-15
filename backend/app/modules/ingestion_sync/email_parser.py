import io
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr, parsedate_to_datetime

import extract_msg

_OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ZIP_MAGIC = b"PK\x03\x04"
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_ELIGIBLE_IMAGE_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
_ELIGIBLE_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass(frozen=True)
class EmailImageAttachment:
    filename: str | None
    content_type: str | None
    content_id: str | None
    data: bytes


@dataclass(frozen=True)
class ParsedEmailMessage:
    filename: str
    sender_email: str
    sender_name: str | None
    subject: str
    received_at: datetime
    internet_message_id: str | None
    body_text: str
    images: tuple[EmailImageAttachment, ...] = ()


def _is_eligible_image_candidate(content_type: str | None, filename: str | None) -> bool:
    ctype = (content_type or "").replace("\x00", "").split(";")[0].strip().lower()
    if ctype in _ELIGIBLE_IMAGE_TYPES:
        return True
    if ctype and ctype != "application/octet-stream":
        return False
    if filename:
        ext = os.path.splitext(filename.replace("\x00", "").strip().lower())[1]
        return ext in _ELIGIBLE_IMAGE_EXTS
    return False


def _clean_cid(raw_cid: str | None) -> str | None:
    if not raw_cid:
        return None
    cleaned = raw_cid.replace("\x00", "").strip().strip("<>").strip()
    return cleaned[:255] or None


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "upload.eml").replace("\x00", "")
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned[:200] or "message"


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    return value.replace("\x00", "").strip()


def _parse_sender(raw_from: str | None) -> tuple[str, str | None]:
    name, addr = parseaddr(_clean_text(raw_from))
    addr = addr.strip().lower()
    if not addr or "@" not in addr:
        return "unknown@invalid.local", name.strip() or None
    return addr[:320], (name.strip()[:255] if name.strip() else None)


def _parse_date(raw_date: str | datetime | None) -> datetime:
    if isinstance(raw_date, datetime):
        return raw_date if raw_date.tzinfo else raw_date.replace(tzinfo=UTC)
    if isinstance(raw_date, str) and raw_date.strip():
        try:
            dt = parsedate_to_datetime(raw_date.strip())
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except Exception:
            pass
    return datetime.now(UTC)


def parse_eml_bytes(filename: str, raw_bytes: bytes) -> ParsedEmailMessage:
    if not raw_bytes or raw_bytes.startswith(_OLE2_MAGIC) or raw_bytes.startswith(_ZIP_MAGIC):
        raise ValueError("File is not a valid .eml MIME message.")
    msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)
    subject = _clean_text(str(msg.get("Subject") or ""))[:500]
    sender_email, sender_name = _parse_sender(str(msg.get("From") or ""))
    received_at = _parse_date(msg.get("Date"))
    internet_id = _clean_text(str(msg.get("Message-ID") or ""))[:512] or None

    plain_parts: list[str] = []
    html_parts: list[str] = []
    images: list[EmailImageAttachment] = []
    if msg.is_multipart():
        for part in msg.walk():
            if part.is_multipart():
                continue
            ctype = part.get_content_type()
            disp = part.get_content_disposition()
            part_filename = _clean_text(part.get_filename()) or None
            if disp != "attachment" and ctype in ("text/plain", "text/html"):
                try:
                    content = part.get_content()
                except Exception:
                    payload = part.get_payload(decode=True)
                    content = payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) else ""
                cleaned = _clean_text(str(content))
                if cleaned:
                    (plain_parts if ctype == "text/plain" else html_parts).append(cleaned)
            elif _is_eligible_image_candidate(ctype, part_filename):
                payload = part.get_payload(decode=True)
                if isinstance(payload, (bytes, bytearray)) and payload:
                    images.append(
                        EmailImageAttachment(
                            filename=part_filename,
                            content_type=ctype,
                            content_id=_clean_cid(str(part.get("Content-ID") or "")) or None,
                            data=bytes(payload),
                        )
                    )
    else:
        ctype = msg.get_content_type()
        if ctype in ("text/plain", "text/html"):
            try:
                content = msg.get_content()
            except Exception:
                payload = msg.get_payload(decode=True)
                content = payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) else ""
            cleaned = _clean_text(str(content))
            if cleaned:
                (plain_parts if ctype == "text/plain" else html_parts).append(cleaned)

    body = "\n".join(plain_parts) if plain_parts else "\n".join(html_parts)
    if not subject and not body:
        raise ValueError("Parsed .eml message contains neither subject nor body.")

    return ParsedEmailMessage(
        filename=sanitize_filename(filename),
        sender_email=sender_email,
        sender_name=sender_name,
        subject=subject or "(No subject)",
        received_at=received_at,
        internet_message_id=internet_id,
        body_text=body,
        images=tuple(images),
    )


def parse_msg_bytes(filename: str, raw_bytes: bytes) -> ParsedEmailMessage:
    if not raw_bytes or not raw_bytes.startswith(_OLE2_MAGIC):
        raise ValueError("File is not a valid Outlook .msg OLE2 compound file.")
    msg = extract_msg.Message(io.BytesIO(raw_bytes))
    try:
        subject = _clean_text(msg.subject)[:500]
        sender_email, sender_name = _parse_sender(msg.sender)
        received_at = _parse_date(msg.date)
        internet_id = _clean_text(getattr(msg, "messageId", None))[:512] or None

        body = _clean_text(msg.body)
        if not body:
            html_body = getattr(msg, "htmlBody", None)
            if isinstance(html_body, bytes):
                body = _clean_text(html_body.decode("utf-8", errors="replace"))
            elif isinstance(html_body, str):
                body = _clean_text(html_body)

        if not subject and not body:
            raise ValueError("Parsed .msg message contains neither subject nor body.")

        images: list[EmailImageAttachment] = []
        for att in getattr(msg, "attachments", None) or []:
            data = getattr(att, "data", None)
            if not isinstance(data, (bytes, bytearray)) or not data:
                continue
            raw_name = _clean_text(
                getattr(att, "longFilename", None) or getattr(att, "shortFilename", None) or getattr(att, "name", None)
            ) or None
            mime = _clean_text(getattr(att, "mimetype", None)) or None
            if not _is_eligible_image_candidate(mime, raw_name):
                continue
            images.append(
                EmailImageAttachment(
                    filename=raw_name,
                    content_type=mime,
                    content_id=_clean_cid(getattr(att, "cid", None)),
                    data=bytes(data),
                )
            )

        return ParsedEmailMessage(
            filename=sanitize_filename(filename),
            sender_email=sender_email,
            sender_name=sender_name,
            subject=subject or "(No subject)",
            received_at=received_at,
            internet_message_id=internet_id,
            body_text=body,
            images=tuple(images),
        )
    finally:
        msg.close()


def parse_email_upload(filename: str, raw_bytes: bytes) -> ParsedEmailMessage:
    lower = (filename or "").lower().strip()
    if lower.endswith(".eml"):
        return parse_eml_bytes(filename, raw_bytes)
    if lower.endswith(".msg"):
        return parse_msg_bytes(filename, raw_bytes)
    raise ValueError("Unsupported file format. Only .eml and .msg files are allowed.")
