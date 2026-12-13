from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent
HOSTED_SEED_PATH = Path(__file__).resolve().parent / "hosted_seed.json"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "OrgRAG"
    app_version: str = "1.0.0"
    log_level: str = "INFO"
    secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 60 * 24
    cors_origins: str = "http://localhost:5173,http://localhost:8000"

    llm_provider: str = "openai"
    openai_api_key: str = ""
    openai_base_url: str = ""
    google_api_key: str = ""
    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    llm_reasoning_effort: str = "low"

    data_dir: Path = BASE_DIR / "data"
    chroma_dir: Path | None = None
    upload_dir: Path | None = None
    database_url: str = ""
    max_upload_mb: int = 25

    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_local_path: Path | None = None
    pg_dsn: str = "postgresql://rag:rag@localhost:5433/rag"
    pg_embedded: bool = False
    pg_data_dir: Path | None = None

    hosted_demo: bool = False
    hosted_reset: bool = False

    admin_email: str = "admin@company.com"
    admin_password: str = "ChangeMe123!"
    admin_name: str = "System Administrator"

    top_k: int = 4
    max_agent_steps: int = 4
    max_evidence_chunks: int = 10

    @property
    def chroma_path(self) -> Path:
        return Path(self.chroma_dir) if self.chroma_dir else self.data_dir / "chroma"

    @property
    def uploads_path(self) -> Path:
        return Path(self.upload_dir) if self.upload_dir else self.data_dir / "uploads"

    @property
    def pg_embedded_path(self) -> Path:
        return Path(self.pg_data_dir) if self.pg_data_dir else self.data_dir / "pg"

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'org_rag.db').as_posix()}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def provider(self) -> str:
        value = (self.llm_provider or "openai").strip().lower()
        if value not in {"openai", "google"}:
            raise ValueError("LLM_PROVIDER must be either 'openai' or 'google'.")
        return value

    @property
    def llm_api_key(self) -> str:
        if self.provider == "google":
            return self.google_api_key.strip()
        return self.openai_api_key.strip()

    @property
    def llm_base_url(self) -> str | None:
        configured = self.openai_base_url.strip()
        if configured:
            return configured
        if self.provider == "google":
            return "https://generativelanguage.googleapis.com/v1beta/openai/"
        return None

    @property
    def frontend_dist(self) -> Path:
        return BASE_DIR / "frontend" / "dist"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
