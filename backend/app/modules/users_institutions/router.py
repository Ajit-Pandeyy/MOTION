from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AuthorizationError, MotionError
from app.core.security import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, verify_password
from app.modules.authentication.dependencies import get_current_user, require_csrf
from app.modules.background_jobs.models import AuditLog
from app.modules.users_institutions.models import User
from app.modules.users_institutions.schemas import (
    PreferencesResponse,
    PreferencesUpdateRequest,
    ProfileResponse,
    ProfileUpdateRequest,
)
from app.modules.users_institutions.service import UserProfileService

router = APIRouter(tags=["profile-and-preferences"])
_service = UserProfileService()


@router.get("/profile", response_model=ProfileResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return _service.get_profile(db, current_user)


@router.patch("/profile", response_model=ProfileResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return _service.update_profile(db, current_user, payload)


@router.get("/preferences", response_model=PreferencesResponse)
def get_my_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PreferencesResponse:
    return _service.get_preferences(db, current_user)


@router.put("/preferences", response_model=PreferencesResponse)
def update_my_preferences(
    payload: PreferencesUpdateRequest,
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> PreferencesResponse:
    return _service.update_preferences(db, current_user, payload)


class AccountDeleteRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


@router.post("/profile/deactivate", dependencies=[Depends(require_csrf)])
def deactivate_my_account(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if current_user.role == "admin":
        raise AuthorizationError("Administrators cannot self-deactivate via student profile endpoint.")
    current_user.is_active = False
    current_user.session_version += 1
    db.add(
        AuditLog(
            institution_id=current_user.institution_id,
            actor_user_id=current_user.id,
            action="user_account_deactivated",
            resource_type="user",
            resource_id=str(current_user.id),
            metadata_json={"self_initiated": True},
        )
    )
    db.commit()
    response.delete_cookie(SESSION_COOKIE_NAME)
    response.delete_cookie(CSRF_COOKIE_NAME)
    return {"status": "deactivated"}


@router.delete("/profile/account", dependencies=[Depends(require_csrf)])
def delete_my_account(
    payload: AccountDeleteRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if current_user.role == "admin":
        raise AuthorizationError("Administrators cannot self-delete via student profile endpoint.")
    if not current_user.password_hash or not verify_password(current_user.password_hash, payload.password):
        raise MotionError("Password confirmation failed.", code="invalid_credentials", status_code=401)

    deleted_user_id = str(current_user.id)
    institution_id = current_user.institution_id
    db.delete(current_user)
    db.flush()
    db.add(
        AuditLog(
            institution_id=institution_id,
            actor_user_id=None,
            action="user_account_permanently_deleted",
            resource_type="user",
            resource_id=deleted_user_id,
            metadata_json={"self_initiated": True},
        )
    )
    db.commit()
    response.delete_cookie(SESSION_COOKIE_NAME)
    response.delete_cookie(CSRF_COOKIE_NAME)
    return {"status": "deleted"}
