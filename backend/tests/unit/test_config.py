"""Settings: database URLs from hosting providers, and the production safety check."""

import pytest

from app.core.config import Settings, to_asyncpg_url

SAFE = {
    "environment": "production",
    "jwt_secret": "x" * 48,
    "app_db_password": "testpasswordtestpassword",
    "database_url": "postgresql://kb_app:testpasswordtestpassword@db.example.com/kb",
    "s3_secret_key": "real-secret",
    "llm_api_key": "real-key",
}


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (  # Neon's connection string, exactly as the console shows it
            "postgresql://owner:pw@ep-x.aws.neon.tech/neondb?sslmode=require&channel_binding=require",
            "postgresql+asyncpg://owner:pw@ep-x.aws.neon.tech/neondb?ssl=require",
        ),
        ("postgres://u:p@host:5432/db", "postgresql+asyncpg://u:p@host:5432/db"),
        (  # already correct: unchanged
            "postgresql+asyncpg://kb_app:pw@localhost:5433/kb",
            "postgresql+asyncpg://kb_app:pw@localhost:5433/kb",
        ),
    ],
)
def test_database_urls_are_converted_for_asyncpg(given: str, expected: str) -> None:
    assert to_asyncpg_url(given) == expected


def test_settings_convert_urls_when_loaded() -> None:
    settings = Settings(database_url="postgresql://u:p@h/db?sslmode=require")
    assert settings.database_url == "postgresql+asyncpg://u:p@h/db?ssl=require"


def test_development_defaults_are_fine_locally() -> None:
    assert Settings(environment="local").production_problems() == []


def test_development_defaults_are_refused_in_production() -> None:
    # Every value given explicitly: other tests set some of these as environment variables
    problems = Settings(
        environment="production",
        jwt_secret="change-me",
        app_db_password="kb_app_dev_password",
        s3_secret_key="kbadmin-secret",
        llm_api_key="",
    ).production_problems()

    joined = " ".join(problems)
    for setting in ("JWT_SECRET", "APP_DB_PASSWORD", "S3_SECRET_KEY", "LLM_API_KEY"):
        assert setting in joined


def test_safe_production_settings_pass() -> None:
    assert Settings(**SAFE).production_problems() == []  # type: ignore[arg-type]


def test_database_password_must_match_the_app_password() -> None:
    settings = Settings(**{**SAFE, "app_db_password": "another-long-random-value"})  # type: ignore[arg-type]
    assert any("DATABASE_URL" in problem for problem in settings.production_problems())
