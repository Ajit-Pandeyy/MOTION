import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import Settings
from app.core.errors import AuthorizationError, MotionError

SESSION_COOKIE_NAME = "motion_session"
CSRF_COOKIE_NAME = "motion_csrf"
OAUTH_STATE_COOKIE_NAME = "motion_oauth_state"


def _derive_dev_fernet_key(secret_key: str) -> bytes:
    digest = hashlib.sha256(secret_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet(settings: Settings) -> Fernet:
    key = settings.token_encryption_key.strip()
    if not key or key.startswith("replace-with"):
        if settings.app_env == "production":
            raise MotionError(
                "TOKEN_ENCRYPTION_KEY must be configured in production.",
                code="configuration_error",
                status_code=500,
            )
        return Fernet(_derive_dev_fernet_key(settings.secret_key))
    return Fernet(key.encode("utf-8"))


def encrypt_token_cache(raw_cache: str, settings: Settings) -> str:
    return get_fernet(settings).encrypt(raw_cache.encode("utf-8")).decode("utf-8")


def decrypt_token_cache(encrypted_cache: str, settings: Settings) -> str:
    try:
        return get_fernet(settings).decrypt(encrypted_cache.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise MotionError(
            "Stored token cache could not be decrypted.",
            code="token_decryption_failed",
            status_code=500,
        ) from exc


def sign_payload(payload: dict, secret: str, ttl_seconds: int = 86400 * 7) -> str:
    exp = int((datetime.now(UTC) + timedelta(seconds=ttl_seconds)).timestamp())
    body = {**payload, "exp": exp}
    raw = base64.urlsafe_b64encode(json.dumps(body, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def verify_signed_payload(token: str, secret: str) -> dict | None:
    if "." not in token:
        return None
    raw, sig = token.rsplit(".", 1)
    expected = hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict) or data.get("exp", 0) < int(datetime.now(UTC).timestamp()):
        return None
    return data


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def verify_csrf(cookie_token: str | None, header_token: str | None) -> None:
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        raise AuthorizationError("Invalid or missing CSRF token.", code="csrf_invalid")


_password_hasher = PasswordHasher()
_DUMMY_HASH = _password_hasher.hash("motion-constant-time-dummy-password")


def hash_password(password: str) -> str:
    """Hash a password using Argon2id with a random per-user salt."""
    return _password_hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Verify a password against an Argon2id hash with constant-time dummy fallback."""
    if not password_hash:
        try:
            _password_hasher.verify(_DUMMY_HASH, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            pass
        return False
    try:
        return bool(_password_hasher.verify(password_hash, password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
