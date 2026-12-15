from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.authentication.dependencies import get_current_user
from app.modules.bookmarks_personalization.recommendations import RecommendationService
from app.modules.bookmarks_personalization.schemas import (
    NextMoveResponse,
    RecommendationListResponse,
)
from app.modules.users_institutions.models import User

router = APIRouter(prefix="/recommendations", tags=["recommendations"])
_service = RecommendationService()


@router.get("", response_model=RecommendationListResponse)
def list_recommendations(
    category: str | None = Query(default=None, max_length=64),
    subcategory: str | None = Query(default=None, max_length=64),
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecommendationListResponse:
    return _service.get_recommendations(
        db=db,
        current_user=current_user,
        category=category,
        subcategory=subcategory,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.get("/next-moves", response_model=list[NextMoveResponse])
def list_next_moves(
    limit: int = Query(default=3, ge=1, le=10),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NextMoveResponse]:
    return _service.get_next_moves(db=db, current_user=current_user, limit=limit)
