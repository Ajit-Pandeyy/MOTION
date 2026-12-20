import pytest

from app.core.config import Settings, validate_production_settings


def test_validate_production_settings_allows_development_defaults() -> None:
    dev_settings = Settings(app_env="development")
    validate_production_settings(dev_settings)

    test_settings = Settings(app_env="test")
    validate_production_settings(test_settings)


def test_validate_production_settings_rejects_insecure_production_config() -> None:
    with pytest.raises(ValueError, match="SECRET_KEY"):
        validate_production_settings(Settings(app_env="production"))

    with pytest.raises(ValueError, match="CSRF_SECRET"):
        validate_production_settings(
            Settings(app_env="production", secret_key="strong-prod-secret-key-value")
        )

    with pytest.raises(ValueError, match="TOKEN_ENCRYPTION_KEY"):
        validate_production_settings(
            Settings(
                app_env="production",
                secret_key="strong-prod-secret-key-value",
                csrf_secret="strong-prod-csrf-secret-value",
            )
        )

    with pytest.raises(ValueError, match="SESSION_COOKIE_SECURE"):
        validate_production_settings(
            Settings(
                app_env="production",
                secret_key="strong-prod-secret-key-value",
                csrf_secret="strong-prod-csrf-secret-value",
                token_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
                session_cookie_secure=False,
            )
        )

    with pytest.raises(ValueError, match="APP_DEBUG"):
        validate_production_settings(
            Settings(
                app_env="production",
                secret_key="strong-prod-secret-key-value",
                csrf_secret="strong-prod-csrf-secret-value",
                token_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
                session_cookie_secure=True,
                app_debug=True,
            )
        )


def test_validate_production_settings_accepts_hardened_production_config() -> None:
    prod_settings = Settings(
        app_env="production",
        app_debug=False,
        secret_key="strong-prod-secret-key-value",
        csrf_secret="strong-prod-csrf-secret-value",
        token_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        session_cookie_secure=True,
        frontend_origin="https://motion.abes.ac.in",
        backend_base_url="https://motion.abes.ac.in",
        database_url="postgresql+psycopg://motion:strong-prod-db-password@db.internal:5432/motion",
        llm_provider="none",
    )
    validate_production_settings(prod_settings)
