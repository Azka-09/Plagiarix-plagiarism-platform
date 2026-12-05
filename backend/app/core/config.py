from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", PROJECT_ROOT / "backend" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Plagiarix - Originality, verified."
    environment: str = "development"

    database_url: str = "postgresql+psycopg://plagiarism:plagiarism@localhost:5432/plagiarism"
    # Development placeholders; rejected when ENVIRONMENT=production.
    secret_key: str = "change-me"  # noqa: S105
    jwt_secret: str = "change-me-too"  # noqa: S105
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 8

    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"

    upload_directory: Path = PROJECT_ROOT / "data" / "uploads"
    report_directory: Path = PROJECT_ROOT / "data" / "reports"
    cache_directory: Path = PROJECT_ROOT / "data" / "cache"
    max_upload_mb: int = 15
    max_files_per_upload: int = 10

    model_name: str = "sentence-transformers/LaBSE"
    model_revision: str | None = None  # pin a Hugging Face commit hash for reproducible results
    embedding_backend: str = "auto"  # auto | transformer | lexical
    ai_perplexity_model: str | None = None  # e.g. "gpt2"; English-only optional signal

    semantic_threshold: float = 0.75
    lexical_threshold: float = 0.55
    code_threshold: float = 0.6
    retrieval_top_k: int = 8
    max_followup_rounds: int = 2
    analysis_timeout_seconds: int = 600

    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["http://localhost:5173"])
    login_rate_limit_per_minute: int = 10
    upload_rate_limit_per_minute: int = 20

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value):
        if isinstance(value, str) and not value.startswith("["):
            return [o.strip() for o in value.split(",") if o.strip()]
        return value

    @field_validator("upload_directory", "report_directory", "cache_directory", mode="after")
    @classmethod
    def resolve_dir(cls, value: Path) -> Path:
        path = value if value.is_absolute() else (PROJECT_ROOT / value)
        path.mkdir(parents=True, exist_ok=True)
        return path.resolve()

    @model_validator(mode="after")
    def refuse_default_secrets_in_production(self):
        if self.environment == "production":
            weak = [
                n
                for n in ("secret_key", "jwt_secret")
                if getattr(self, n).startswith(("change-me", "dev-")) or len(getattr(self, n)) < 32
            ]
            if weak:
                raise ValueError(f"Set strong values (32+ chars) for {', '.join(weak).upper()} in production.")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
