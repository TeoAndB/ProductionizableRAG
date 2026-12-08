"""Settings from .env (pydantic-settings). One home for connection details; no secrets in code."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=WORKSPACE_ROOT / ".env", extra="ignore")

    postgres_user: str = "rag"
    postgres_password: str
    postgres_db: str = "rag"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    litellm_master_key: str
    litellm_base_url: str = "http://localhost:4000"

    embed_alias: str = "embed"
    embed_dim: int = 768
    embed_batch_size: int = 32

    # Core AI Service (core-ai-service stage 01)
    # "dev" allows the X-User-Groups header (D21/D23); any other value will require a token
    app_env: str = "dev"
    app_version: str = "0.1.0"
    health_timeout_s: float = 3.0

    # Chat client (core-ai-service stage 02). Above LiteLLM's 60 s router timeout, so the proxy's fallback
    # chain gets to finish before the client gives up.
    llm_timeout_s: float = 150.0
    llm_connect_timeout_s: float = 2.0

    # Retrieval (core-ai-service stage 03): candidates per search, fused with Reciprocal Rank Fusion
    retrieval_top_k: int = 5
    retrieval_candidates: int = 50
    rrf_k: int = 60

    # Answer graph (core-ai-service stage 04). One chat model for every step by default: on the 4 GB GPU
    # only one chat model fits next to the embedding model, and switching costs seconds (stage 04 report).
    guardrail_alias: str = "chat-primary"
    grade_alias: str = "chat-primary"
    rewrite_alias: str = "chat-primary"
    generate_alias: str = "chat-primary"
    general_alias: str = "chat-primary"
    max_retrieval_attempts: int = 2  # the first search + at most one rewritten search
    max_generate_attempts: int = 2  # a second try when the citations don't check out

    # /ask (core-ai-service stage 05): graphs running at once; the GPU serves one model call at a time anyway
    ask_max_concurrent: int = 2
    ask_queue_timeout_s: float = 30.0  # waiting longer than this -> 503 busy

    # Tracing (core-ai-service stage 06, D31): Langfuse Cloud EU. Off unless both keys and the salt are set.
    langfuse_public_key: str = ""
    langfuse_secret_key: SecretStr = SecretStr("")
    langfuse_host: str = "https://cloud.langfuse.com"
    langfuse_timeout_s: int = 2  # per export attempt; exports run in a background thread
    trace_salt: SecretStr = SecretStr("")  # HMAC key for user ids in traces (never the login name itself)
    trace_restricted_content: bool = False  # true only for debugging with synthetic data: turns masking off
    git_sha: str = "unknown"  # the release on every trace; a Docker build argument
    # Hosted mode (deployment stage 01, D29): APP_ENV=hosted turns on the login. Values written by ./host.sh.
    session_secret: str = ""  # >= 32 characters; signs the session cookie
    hosted_users: str = ""  # JSON: {"username": {"groups": [...], "hash": "scrypt:..."}}; hashes only
    session_hours: float = 12.0
    login_max_failures: int = 5
    login_lockout_minutes: float = 15.0

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def psycopg_dsn(self) -> str:
        return (
            f"host={self.postgres_host} port={self.postgres_port} dbname={self.postgres_db} "
            f"user={self.postgres_user} password={self.postgres_password}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
