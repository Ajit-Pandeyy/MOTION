from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MOTION"
    app_env: str = "development"
    app_debug: bool = False
    api_v1_prefix: str = "/api/v1"
    frontend_origin: str = "http://localhost:5173"
    backend_base_url: str = "http://localhost:8000"

    secret_key: str = "dev-insecure-secret-key-change-me"
    csrf_secret: str = "dev-insecure-csrf-secret-change-me"
    token_encryption_key: str = ""
    session_cookie_secure: bool = False

    database_url: str = "postgresql+psycopg://motion:motion_dev_password@localhost:5432/motion"

    microsoft_client_id: str = ""
    microsoft_client_secret: str = ""
    microsoft_tenant_id: str = "common"
    microsoft_redirect_uri: str = "http://localhost:8000/api/v1/auth/microsoft/callback"
    microsoft_use_mock: bool = True

    llm_provider: str = "none"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: float = 20.0
    llm_max_retries: int = 2

    source_retention_days: int = 90
    log_level: str = "INFO"

    allowed_institution_slug: str = "abes"
    allowed_institution_name: str = "ABES Engineering College"
    allowed_email_domain: str = "abes.ac.in"
    auth_login_rate_limit_per_minute: int = 10
    auth_register_rate_limit_per_minute: int = 5

    import_max_files_per_batch: int = 25
    import_max_file_bytes: int = 5 * 1024 * 1024
    import_max_batch_bytes: int = 25 * 1024 * 1024

    media_storage_dir: str = "media_storage"
    media_max_image_bytes: int = 10 * 1024 * 1024
    media_max_pixels: int = 25_000_000
    media_max_dimension: int = 6000
    media_max_images_per_message: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()


def validate_production_settings(settings: Settings) -> None:
    """Fail fast if unsafe development defaults are active in production."""
    if settings.app_env != "production":
        return

    insecure_prefixes = ("dev-insecure-", "replace-with-")
    if not settings.secret_key or settings.secret_key.startswith(insecure_prefixes) or len(settings.secret_key) < 24:
        raise ValueError("SECRET_KEY must be set to a strong random value (>=24 chars) in production.")
    if not settings.csrf_secret or settings.csrf_secret.startswith(insecure_prefixes) or len(settings.csrf_secret) < 24:
        raise ValueError("CSRF_SECRET must be set to a strong random value (>=24 chars) in production.")
    if not settings.token_encryption_key or settings.token_encryption_key.startswith(insecure_prefixes):
        raise ValueError("TOKEN_ENCRYPTION_KEY must be set in production.")
    if not settings.session_cookie_secure:
        raise ValueError("SESSION_COOKIE_SECURE must be true in production.")
    if settings.app_debug:
        raise ValueError("APP_DEBUG must be false in production.")

    origin = settings.frontend_origin.strip().lower()
    if not origin.startswith("https://") or origin == "*":
        raise ValueError("FRONTEND_ORIGIN must be an explicit https:// origin in production.")

    backend_url = settings.backend_base_url.strip().lower()
    if not backend_url.startswith("https://"):
        raise ValueError("BACKEND_BASE_URL must use https:// in production.")

    if "motion_dev_password" in settings.database_url:
        raise ValueError("DATABASE_URL must not use the default development password in production.")

    if settings.llm_provider.strip().lower() == "mock":
        raise ValueError("LLM_PROVIDER=mock is not permitted in production.")
