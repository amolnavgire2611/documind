# Author: Amol Navgire
from functools import lru_cache
import secrets

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    database_url: str = "sqlite:///./documind.db"
    # A per-process development key avoids a predictable signing key without
    # requiring local developers to configure a secret manager. Production
    # requires an explicitly configured stable secret.
    jwt_secret: str = secrets.token_urlsafe(48)
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    upload_dir: str = "backend/uploads"
    max_upload_size_mb: int = 25
    max_document_pages: int = 500
    chunk_size: int = 1200
    chunk_overlap: int = 150
    embedding_provider: str = "mock"
    embedding_model: str = "mock-hash-384"
    embedding_dimensions: int = 384
    llm_provider: str = "mock"
    llm_model: str = "mock-local"
    llm_api_key: str = ""
    embedding_api_key: str = ""
    openai_api_base: str = ""
    llm_api_base: str = ""
    embedding_api_base: str = ""
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = ""
    celery_result_backend: str = ""
    trust_proxy_headers: bool = False
    retrieval_top_k: int = 5
    similarity_threshold: float = 0.15
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"
    # Email delivery (SMTP)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_tls: bool = True
    smtp_from: str = "DocuMind <noreply@documind.local>"
    # Account lockout
    lockout_max_attempts: int = 5
    lockout_duration_minutes: int = 30
    # Quotas
    max_documents_per_user: int = 10000
    max_storage_bytes_per_user: int = 10_737_418_240  # 10 GB
    # Retention
    default_retention_days: int = 0  # 0 = disabled

    @model_validator(mode="after")
    def validate_runtime_configuration(self):
        production = self.app_env.lower() in {"production", "prod"}
        if production and "jwt_secret" not in self.model_fields_set:
            raise ValueError("JWT_SECRET must be explicitly configured in production")
        if len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters")
        if self.max_upload_size_mb < 1:
            raise ValueError("MAX_UPLOAD_SIZE_MB must be greater than zero")
        if self.max_document_pages < 1:
            raise ValueError("MAX_DOCUMENT_PAGES must be greater than zero")
        if self.embedding_dimensions < 1:
            raise ValueError("EMBEDDING_DIMENSIONS must be greater than zero")
        if self.embedding_provider not in {"mock", "openai-compatible"}:
            raise ValueError("EMBEDDING_PROVIDER must be mock or openai-compatible")
        if self.llm_provider not in {"mock", "openai-compatible"}:
            raise ValueError("LLM_PROVIDER must be mock or openai-compatible")
        if production and (self.embedding_provider == "mock" or self.llm_provider == "mock"):
            raise ValueError("Production requires configured non-mock embedding and LLM providers")
        if production and (not self.embedding_api_key or not self.llm_api_key):
            raise ValueError("Production requires EMBEDDING_API_KEY and LLM_API_KEY")
        if production and not self.smtp_host:
            raise ValueError("Production requires SMTP_HOST for email delivery")
        if self.lockout_max_attempts < 1:
            raise ValueError("LOCKOUT_MAX_ATTEMPTS must be greater than zero")
        if self.lockout_duration_minutes < 1:
            raise ValueError("LOCKOUT_DURATION_MINUTES must be greater than zero")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
