"""App settings, loaded from environment variables and the root .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> parents[3] is the repo root (where .env lives)
ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    app_name: str = "Company Knowledge Bot"
    app_version: str = "0.1.0"
    environment: str = "local"

    # The app connects as kb_app: a normal user, so Row-Level Security applies to it
    database_url: str = "postgresql+asyncpg://kb_app:kb_app_dev_password@localhost:5433/kb"
    # Migrations connect as the owner (postgres), which creates tables, kb_app and policies
    migrations_database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5433/kb"
    # Password given to kb_app when the migration creates it
    app_db_password: str = "kb_app_dev_password"

    redis_url: str = "redis://localhost:6379/0"
    # Background jobs wait here (separate Redis database from the rate limiter)
    celery_broker_url: str = "redis://localhost:6379/1"

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    invite_days: int = 7

    # Rate limiting
    rate_limit_enabled: bool = True
    auth_requests_per_ip_per_minute: int = 30
    login_max_failures: int = 5
    login_lockout_seconds: int = 900  # 15 minutes

    # File storage (S3-compatible: RustFS locally, AWS S3 or similar in production)
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "kbadmin"
    s3_secret_key: str = "kbadmin-secret"
    s3_bucket: str = "kb-documents"
    s3_region: str = "us-east-1"
    max_upload_mb: int = 25

    # Chunking (sizes in characters)
    chunk_size_chars: int = 1000
    chunk_overlap_chars: int = 150

    # Embeddings: turning text into vectors that capture meaning
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_cache_dir: str = str(ROOT_DIR / ".cache" / "fastembed")

    # LLM through LiteLLM. Model names change often: check your provider's model list.
    llm_model: str = "groq/openai/gpt-oss-20b"
    llm_api_key: str = ""
    llm_fallback_model: str = ""  # optional second provider, used if the first one fails
    llm_fallback_api_key: str = ""
    llm_timeout_seconds: float = 30
    llm_max_retries: int = 2
    llm_max_tokens: int = 1500
    answer_top_k: int = 6  # how many chunks to give the LLM
    chat_history_messages: int = 6  # earlier messages sent along with a follow-up question
    retrieval_max_attempts: int = 2  # searches per question (a retry uses a reworded query)

    # Limits on AI questions (protect the free LLM quota, and later your bill)
    ai_questions_per_user_per_minute: int = 10
    ai_questions_per_org_per_day: int = 200


@lru_cache
def get_settings() -> Settings:
    """Create the settings once and reuse them everywhere."""
    return Settings()
