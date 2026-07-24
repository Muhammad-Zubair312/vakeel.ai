"""Application settings, loaded from environment variables / .env file."""

from functools import lru_cache
from typing import Annotated, List, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    # --- App ---
    APP_NAME: str = "Vakeel.ai"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False
    SECRET_KEY: str  # must be set in env — used to sign JWTs

    # --- CORS ---
    # NoDecode: pydantic-settings otherwise tries to JSON-parse the raw env
    # string for any complex-typed field *before* validators run, so the
    # CSV-splitting validator below would never get a chance to fire.
    CORS_ORIGINS: Annotated[List[str], NoDecode] = ["http://localhost:3000"]

    # --- Database (PostgreSQL) ---
    DATABASE_URL: str  # postgresql+asyncpg://user:pass@host:5432/vakeel

    # --- Neo4j (Context Graph) ---
    NEO4J_URI: str
    NEO4J_USERNAME: str
    NEO4J_PASSWORD: str

    # --- ChromaDB (vector store) ---
    CHROMA_HOST: str = "localhost"
    CHROMA_PORT: int = 8001

    # --- Redis (cache + Celery broker) ---
    REDIS_URL: str

    # --- LLM providers ---
    GOOGLE_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""

    # --- DeepSeek (agent reasoning — Planner/Retriever/Validator in app/agents/) ---
    DEEPSEEK_API_KEY: str
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"

    # --- Langfuse (observability) ---
    LANGFUSE_SECRET_KEY: str
    LANGFUSE_PUBLIC_KEY: str
    LANGFUSE_HOST: str = "https://cloud.langfuse.com"

    # --- CourtListener (data ingestion) ---
    COURTLISTENER_API_BASE: str = "https://www.courtlistener.com/api/rest/v3"
    COURTLISTENER_API_TOKEN: str = ""

    # --- Agent guardrails ---
    AGENT_LOOP_BUDGET: int = 8
    AGENT_TOOL_BUDGET: int = 15
    AGENT_TOKEN_BUDGET: int = 12000
    AGENT_TIMEOUT_SECONDS: int = 30

    # --- Rate limits (per firm, per calendar month) ---
    QUERIES_PER_MONTH_SOLO: int = 500
    QUERIES_PER_MONTH_FIRM: int = 99999  # effectively unlimited

    # --- Rate limits (burst protection, per firm) ---
    RATE_LIMIT_PER_MINUTE: int = 10
    RATE_LIMIT_SOFT_WARNING_THRESHOLD: float = 0.8  # warn at 80% of monthly quota

    # --- Semantic/research cache ---
    RESEARCH_CACHE_TTL_SECONDS: int = 24 * 60 * 60

    # --- JWT ---
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # --- Database connection pool ---
    # Explicit bounds so a traffic spike or a leaked-connection bug degrades
    # into 503s/queueing instead of exhausting Postgres's max_connections
    # and taking down every other consumer of the same database.
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT_SECONDS: int = 30

    # --- Neo4j / Redis connection pools ---
    NEO4J_MAX_CONNECTION_POOL_SIZE: int = 50
    REDIS_MAX_CONNECTIONS: int = 50

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_csv_origins(cls, value: object) -> object:
        # Allow CORS_ORIGINS to be set as a comma-separated string in .env
        # (e.g. CORS_ORIGINS=https://app.vakeel.ai,http://localhost:3000)
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Cached Settings singleton — use as a FastAPI dependency or import directly."""
    return Settings()
