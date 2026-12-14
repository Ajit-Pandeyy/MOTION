import uuid
from collections.abc import Callable

from fastapi import Cookie, Depends, Header
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import AuthorizationError, MotionError
from app.core.security import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    verify_csrf,
    verify_signed_payload,
)
from app.modules.users_institutions.models import User


def get_authenticated_user(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> User:
    """Validate signed session cookie including session_version; allows pending_approval and approved."""
    if not session_cookie:
        raise MotionError("Authentication required.", code="unauthorized", status_code=401)
    payload = verify_signed_payload(session_cookie, settings.secret_key)
    if not payload or "user_id" not in payload or "session_version" not in payload:
        raise MotionError("Invalid or expired session.", code="unauthorized", status_code=401)
    if not isinstance(payload["session_version"], int):
        raise MotionError("Invalid session version.", code="unauthorized", status_code=401)
    try:
        user_id = uuid.UUID(payload["user_id"])
    except ValueError as exc:
        raise MotionError("Invalid session subject.", code="unauthorized", status_code=401) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise MotionError("User account not found or inactive.", code="unauthorized", status_code=401)
    if user.session_version != payload["session_version"]:
        raise MotionError("Session has been revoked.", code="session_revoked", status_code=401)
    if user.account_status in ("rejected", "suspended"):
        raise AuthorizationError(
            "Your account is not permitted to access MOTION.",
            code="account_unavailable",
        )
    return user


def get_current_user(
    user: User = Depends(get_authenticated_user),
) -> User:
    """Require an approved, active user account for all student/institutional endpoints."""
    if user.account_status != "approved":
        raise AuthorizationError(
            "Your account is awaiting administrator approval.",
            code="account_pending_approval",
        )
    return user


def get_optional_current_user(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> User | None:
    if not session_cookie:
        return None
    payload = verify_signed_payload(session_cookie, settings.secret_key)
    if not payload or "user_id" not in payload or not isinstance(payload.get("session_version"), int):
        return None
    try:
        user_id = uuid.UUID(payload["user_id"])
    except ValueError:
        return None
    user = db.get(User, user_id)
    if (
        user is None
        or not user.is_active
        or user.session_version != payload["session_version"]
        or user.account_status != "approved"
    ):
        return None
    return user


def require_roles(*allowed_roles: str) -> Callable[..., User]:
    """Server-side RBAC dependency requiring an approved user with one of the allowed roles."""

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise AuthorizationError(
                "You do not have permission to perform this action.",
                code="forbidden_role",
            )
        return current_user

    return _dependency


def require_csrf(
    csrf_cookie: str | None = Cookie(default=None, alias=CSRF_COOKIE_NAME),
    csrf_header: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> None:
    verify_csrf(csrf_cookie, csrf_header)
