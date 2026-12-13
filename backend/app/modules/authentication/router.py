from fastapi import APIRouter, Cookie, Depends, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import MotionError
from app.core.security import (
    CSRF_COOKIE_NAME,
    OAUTH_STATE_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    generate_csrf_token,
)
from app.modules.authentication.dependencies import get_current_user, require_csrf
from app.modules.authentication.msal_client import get_msal_client
from app.modules.authentication.service import AuthService
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import User

router = APIRouter(prefix="/auth", tags=["authentication"])


class LoginStartResponse(BaseModel):
    authorization_url: str
    state: str
    mock_mode: bool


class CurrentUserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    institution_id: str
    csrf_token: str | None = None
    has_connected_mailbox: bool


@router.get("/microsoft/login", response_model=LoginStartResponse)
def microsoft_login(
    response: Response,
    redirect: bool = Query(default=False),
    settings: Settings = Depends(get_settings),
):
    service = AuthService(settings, get_msal_client(settings))
    auth_url, state = service.start_microsoft_login()

    cookie_kwargs = {
        "httponly": True,
        "samesite": "lax",
        "secure": settings.session_cookie_secure,
        "max_age": 600,
    }
    if redirect:
        redir = RedirectResponse(url=auth_url, status_code=302)
        redir.set_cookie(OAUTH_STATE_COOKIE_NAME, state, **cookie_kwargs)
        return redir

    response.set_cookie(OAUTH_STATE_COOKIE_NAME, state, **cookie_kwargs)
    return LoginStartResponse(
        authorization_url=auth_url,
        state=state,
        mock_mode=settings.microsoft_use_mock,
    )


@router.get("/microsoft/callback")
def microsoft_callback(
    request: Request,
    code: str = Query(...),
    state: str = Query(...),
    state_cookie: str | None = Cookie(default=None, alias=OAUTH_STATE_COOKIE_NAME),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    if not state_cookie or state_cookie != state:
        raise MotionError("OAuth state mismatch.", code="oauth_state_mismatch", status_code=400)

    service = AuthService(settings, get_msal_client(settings))
    user, connection, session_token = service.complete_microsoft_login(db, code=code)
    csrf_token = generate_csrf_token()

    accept = request.headers.get("accept", "")
    if "application/json" in accept:
        resp: Response = JSONResponse(
            content={
                "status": "connected",
                "user": {
                    "id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                },
                "mail_connection_id": str(connection.id),
                "csrf_token": csrf_token,
            }
        )
    else:
        resp = RedirectResponse(url=f"{settings.frontend_origin}/settings?connected=1", status_code=302)

    resp.delete_cookie(OAUTH_STATE_COOKIE_NAME)
    resp.set_cookie(
        SESSION_COOKIE_NAME,
        session_token,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
        max_age=86400 * 7,
    )
    resp.set_cookie(
        CSRF_COOKIE_NAME,
        csrf_token,
        httponly=False,
        samesite="lax",
        secure=settings.session_cookie_secure,
        max_age=86400 * 7,
    )
    return resp


@router.get("/me", response_model=CurrentUserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    csrf_cookie: str | None = Cookie(default=None, alias=CSRF_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> CurrentUserResponse:
    connected = db.scalar(
        select(MailConnection).where(
            MailConnection.user_id == current_user.id,
            MailConnection.status == "connected",
        )
    )
    return CurrentUserResponse(
        id=str(current_user.id),
        email=current_user.email,
        display_name=current_user.display_name,
        role=current_user.role,
        institution_id=str(current_user.institution_id),
        csrf_token=csrf_cookie,
        has_connected_mailbox=connected is not None,
    )


@router.post("/logout", dependencies=[Depends(require_csrf)])
def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(SESSION_COOKIE_NAME)
    response.delete_cookie(CSRF_COOKIE_NAME)
    return {"status": "logged_out"}
