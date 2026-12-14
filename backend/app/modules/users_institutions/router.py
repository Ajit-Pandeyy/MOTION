from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.authentication.dependencies import get_current_user, require_csrf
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
