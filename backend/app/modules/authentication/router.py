from fastapi import APIRouter, Cookie, Depends, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import MotionError
from app.core.rate_limit import get_rate_limiter
from app.core.security import (
    CSRF_COOKIE_NAME,
    OAUTH_STATE_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    generate_csrf_token,
)
from app.modules.authentication.dependencies import (
    get_authenticated_user,
    require_csrf,
    require_roles,
)
from app.modules.authentication.msal_client import get_msal_client
from app.modules.authentication.service import AuthService
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import User

router = APIRouter(prefix="/auth", tags=["authentication"])


class CsrfTokenResponse(BaseModel):
    csrf_token: str


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=200)
    email: str = Field(..., min_length=5, max_length=320)
    institution_slug: str = Field(default="abes", min_length=2, max_length=100)
    password: str = Field(..., min_length=10, max_length=256)


class RegisterResponse(BaseModel):
    status: str
    message: str


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., min_length=3, max_length=320)
    password: str = Field(..., min_length=1, max_length=256)


class PasswordResetConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=20, max_length=256)
    new_password: str = Field(..., min_length=10, max_length=256)


class LoginStartResponse(BaseModel):
    authorization_url: str
    state: str
    mock_mode: bool


class CurrentUserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    account_status: str
    institution_id: str
    csrf_token: str | None = None
    has_connected_mailbox: bool


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def _set_auth_cookies(resp: Response, settings: Settings, session_token: str, csrf_token: str) -> None:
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


@router.get("/csrf", response_model=CsrfTokenResponse)
def get_csrf_token(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> CsrfTokenResponse:
    token = generate_csrf_token()
    response.set_cookie(
        CSRF_COOKIE_NAME,
        token,
        httponly=False,
        samesite="lax",
        secure=settings.session_cookie_secure,
        max_age=86400 * 7,
    )
    return CsrfTokenResponse(csrf_token=token)


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
def register_student(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RegisterResponse:
    limiter = get_rate_limiter()
    ip = _client_ip(request)
    limiter.check(f"register:ip:{ip}", settings.auth_register_rate_limit_per_minute)
    limiter.check(
        f"register:email:{payload.email.strip().lower()}",
        settings.auth_register_rate_limit_per_minute,
    )

    service = AuthService(settings)
    service.register_student(
        db,
        full_name=payload.full_name,
        email=payload.email,
        institution_slug=payload.institution_slug,
        password=payload.password,
    )
    return RegisterResponse(
        status="pending_approval",
        message="Registration submitted. Your account is awaiting administrator approval.",
    )


@router.post(
    "/login",
    response_model=CurrentUserResponse,
    dependencies=[Depends(require_csrf)],
)
def login_student(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CurrentUserResponse:
    limiter = get_rate_limiter()
    ip = _client_ip(request)
    normalized_email = payload.email.strip().lower()
    limiter.check(f"login:ip:{ip}", settings.auth_login_rate_limit_per_minute)
    limiter.check(f"login:email:{normalized_email}", settings.auth_login_rate_limit_per_minute)

    service = AuthService(settings)
    user, session_token = service.authenticate_student(db, email=payload.email, password=payload.password)
    csrf_token = generate_csrf_token()
    _set_auth_cookies(response, settings, session_token, csrf_token)

    connected = db.scalar(
        select(MailConnection).where(
            MailConnection.user_id == user.id,
            MailConnection.status == "connected",
        )
    )
    return CurrentUserResponse(
        id=str(user.id),
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        account_status=user.account_status,
        institution_id=str(user.institution_id),
        csrf_token=csrf_token,
        has_connected_mailbox=connected is not None,
    )


@router.get("/microsoft/login", response_model=LoginStartResponse)
def microsoft_login(
    response: Response,
    redirect: bool = Query(default=False),
    _admin: User = Depends(require_roles("admin")),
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
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    if not state_cookie or state_cookie != state:
        raise MotionError("OAuth state mismatch.", code="oauth_state_mismatch", status_code=400)

    service = AuthService(settings, get_msal_client(settings))
    connection = service.bind_admin_mailbox(db, admin_user=admin_user, code=code)

    accept = request.headers.get("accept", "")
    if "application/json" in accept:
        resp: Response = JSONResponse(
            content={
                "status": "connected",
                "mail_connection_id": str(connection.id),
            }
        )
    else:
        resp = RedirectResponse(url=f"{settings.frontend_origin}/settings?connected=1", status_code=302)

    resp.delete_cookie(OAUTH_STATE_COOKIE_NAME)
    return resp


@router.get("/me", response_model=CurrentUserResponse)
def get_me(
    current_user: User = Depends(get_authenticated_user),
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
        account_status=current_user.account_status,
        institution_id=str(current_user.institution_id),
        csrf_token=csrf_cookie,
        has_connected_mailbox=connected is not None,
    )


@router.post("/logout", dependencies=[Depends(require_csrf)])
def logout(
    response: Response,
    current_user: User = Depends(get_authenticated_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    current_user.session_version += 1
    db.commit()
    response.delete_cookie(SESSION_COOKIE_NAME)
    response.delete_cookie(CSRF_COOKIE_NAME)
    return {"status": "logged_out"}


@router.post("/password-reset/confirm", dependencies=[Depends(require_csrf)])
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    limiter = get_rate_limiter()
    ip = _client_ip(request)
    limiter.check(f"pwd_reset:ip:{ip}", settings.auth_login_rate_limit_per_minute)

    service = AuthService(settings)
    service.complete_password_reset(db, token=payload.token, new_password=payload.new_password)
    return {"status": "password_reset_completed"}
