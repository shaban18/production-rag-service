"""Application settings, loaded from environment variables and the .env file.

This is the only module that reads configuration. Secrets (API keys) have
empty defaults here and must be supplied through ``.env`` or the environment,
never written into code.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings. Each field can be overridden by an env var of the same name."""

    # --- Application ---
    APP_NAME: str = "Production RAG Service"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # --- Uploads ---
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB

    # --- Chunking (sizes are in characters) ---
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200

    # --- Embeddings ---
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    EMBEDDING_DIMENSION: int = 384  # must match the embedding model's output size

    # --- Vector store (Qdrant, local on-disk mode) ---
    QDRANT_PATH: str = "data/qdrant"
    QDRANT_COLLECTION: str = "documents"

    # --- Retrieval ---
    TOP_K: int = 5
    MIN_RELEVANCE_SCORE: float = 0.6  # chunks scoring below this are not used

    # --- LLM gateway ---
    # Models are tried in order: the first is the primary, the rest are
    # fallbacks. Format is "<provider>/<model>" (supported providers: gemini,
    # openrouter).
    LLM_MODELS: str = "gemini/gemini-3.5-flash-lite,gemini/gemini-3.5-flash"
    LLM_TIMEOUT_SECONDS: float = 20.0  # per request attempt
    LLM_NUM_RETRIES: int = 1  # extra attempts on the same model before falling back

    # --- API keys (secrets: set in .env only, never in code) ---
    GEMINI_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""  # optional: only needed if a model uses openrouter/

    # Kept for the older direct Gemini client. The gateway uses LLM_MODELS instead.
    GEMINI_MODEL: str = "gemini-3.8-flash"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # ignore unknown variables in .env instead of failing
    )


settings = Settings()