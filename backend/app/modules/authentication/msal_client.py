from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlencode

import msal

from app.core.config import Settings
from app.core.errors import MotionError

# Strictly delegated Mail.Read only; never Mail.Send or Mail.ReadWrite.
DELEGATED_SCOPES = ["Mail.Read"]


@dataclass(frozen=True)
class AuthTokenResult:
    access_token: str
    account_id: str
    email: str
    display_name: str
    serialized_cache: str


class MsalClientProtocol(Protocol):
    def get_authorization_url(self, state: str) -> str: ...
    def exchange_code(self, code: str) -> AuthTokenResult: ...
    def acquire_token_silent(self, serialized_cache: str, account_id: str | None) -> AuthTokenResult: ...


class RealMsalAuthClient:
    """Microsoft Entra ID MSAL authorization-code client (Mail.Read delegated only)."""

    def __init__(self, settings: Settings) -> None:
        if not settings.microsoft_client_id or not settings.microsoft_client_secret:
            raise MotionError(
                "Microsoft Entra ID credentials are not configured.",
                code="microsoft_not_configured",
                status_code=503,
            )
        self._settings = settings
        self._authority = f"https://login.microsoftonline.com/{settings.microsoft_tenant_id}"

    def _build_app(self, cache: msal.SerializableTokenCache | None = None) -> msal.ConfidentialClientApplication:
        return msal.ConfidentialClientApplication(
            client_id=self._settings.microsoft_client_id,
            client_credential=self._settings.microsoft_client_secret,
            authority=self._authority,
            token_cache=cache,
        )

    def get_authorization_url(self, state: str) -> str:
        app = self._build_app()
        return app.get_authorization_request_url(
            scopes=DELEGATED_SCOPES,
            state=state,
            redirect_uri=self._settings.microsoft_redirect_uri,
        )

    def exchange_code(self, code: str) -> AuthTokenResult:
        cache = msal.SerializableTokenCache()
        app = self._build_app(cache=cache)
        result = app.acquire_token_by_authorization_code(
            code=code,
            scopes=DELEGATED_SCOPES,
            redirect_uri=self._settings.microsoft_redirect_uri,
        )
        if "access_token" not in result:
            raise MotionError(
                result.get("error_description") or "Microsoft authorization code exchange failed.",
                code="microsoft_auth_failed",
                status_code=401,
            )
        claims = result.get("id_token_claims") or {}
        email = claims.get("preferred_username") or claims.get("email") or ""
        display_name = claims.get("name") or email or "Student"
        account_id = claims.get("oid") or claims.get("sub") or ""
        return AuthTokenResult(
            access_token=result["access_token"],
            account_id=account_id,
            email=email,
            display_name=display_name,
            serialized_cache=cache.serialize(),
        )

    def acquire_token_silent(self, serialized_cache: str, account_id: str | None) -> AuthTokenResult:
        cache = msal.SerializableTokenCache()
        if serialized_cache:
            cache.deserialize(serialized_cache)
        app = self._build_app(cache=cache)
        accounts = app.get_accounts()
        target = None
        if account_id:
            target = next((a for a in accounts if a.get("local_account_id") == account_id), None)
        if target is None and accounts:
            target = accounts[0]
        if target is None:
            raise MotionError(
                "No cached Microsoft account; reconnect required.",
                code="reconnect_required",
                status_code=401,
            )
        result = app.acquire_token_silent(scopes=DELEGATED_SCOPES, account=target)
        if not result or "access_token" not in result:
            raise MotionError(
                "Silent token acquisition failed; reconnect required.",
                code="reconnect_required",
                status_code=401,
            )
        return AuthTokenResult(
            access_token=result["access_token"],
            account_id=target.get("local_account_id", ""),
            email=target.get("username", ""),
            display_name=target.get("username", ""),
            serialized_cache=cache.serialize(),
        )


class MockMsalAuthClient:
    """Deterministic mock MSAL client for offline development and automated tests."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def get_authorization_url(self, state: str) -> str:
        params = urlencode(
            {
                "client_id": "mock-client-id",
                "response_type": "code",
                "redirect_uri": self._settings.microsoft_redirect_uri,
                "scope": " ".join(DELEGATED_SCOPES),
                "state": state,
                "mock": "true",
            }
        )
        return f"https://login.microsoftonline.com/mock/oauth2/v2.0/authorize?{params}"

    def exchange_code(self, code: str) -> AuthTokenResult:
        if code == "invalid_code":
            raise MotionError("Mock authorization code rejected.", code="microsoft_auth_failed", status_code=401)
        return AuthTokenResult(
            access_token="mock-graph-access-token",
            account_id="mock-oid-student-001",
            email="student@college.edu",
            display_name="Pilot Student",
            serialized_cache='{"AccessToken":{"mock":{"secret":"mock-access-token"}}}',
        )

    def acquire_token_silent(self, serialized_cache: str, account_id: str | None) -> AuthTokenResult:
        if not serialized_cache:
            raise MotionError("Token cache empty; reconnect required.", code="reconnect_required", status_code=401)
        return AuthTokenResult(
            access_token="mock-graph-access-token-refreshed",
            account_id=account_id or "mock-oid-student-001",
            email="student@college.edu",
            display_name="Pilot Student",
            serialized_cache=serialized_cache,
        )


def get_msal_client(settings: Settings) -> MsalClientProtocol:
    if settings.microsoft_use_mock:
        return MockMsalAuthClient(settings)
    return RealMsalAuthClient(settings)
