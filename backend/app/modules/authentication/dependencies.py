import uuid

from fastapi import Cookie, Depends, Header
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import MotionError
from app.core.security import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    verify_csrf,
    verify_signed_payload,
)
from app.modules.users_institutions.models import User


def get_current_user(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> User:
    if not session_cookie:
        raise MotionError("Authentication required.", code="unauthorized", status_code=401)
    payload = verify_signed_payload(session_cookie, settings.secret_key)
    if not payload or "user_id" not in payload:
        raise MotionError("Invalid or expired session.", code="unauthorized", status_code=401)
    try:
        user_id = uuid.UUID(payload["user_id"])
    except ValueError as exc:
        raise MotionError("Invalid session subject.", code="unauthorized", status_code=401) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise MotionError("User account not found or inactive.", code="unauthorized", status_code=401)
    return user


def get_optional_current_user(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> User | None:
    if not session_cookie:
        return None
    payload = verify_signed_payload(session_cookie, settings.secret_key)
    if not payload or "user_id" not in payload:
        return None
    try:
        user_id = uuid.UUID(payload["user_id"])
    except ValueError:
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    return user


def require_csrf(
    csrf_cookie: str | None = Cookie(default=None, alias=CSRF_COOKIE_NAME),
    csrf_header: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> None:
    verify_csrf(csrf_cookie, csrf_header)
