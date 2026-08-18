"""Configuration centralisée. Tout passe par des variables d'environnement,
rien en dur dans le code. Utilise pydantic-settings pour la validation.
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Qdrant ---
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_collection: str = "semantic_cache"

    # --- Redis ---
    redis_url: str = "redis://localhost:6379/0"

    # --- LLM ---
    llm_default_model: str = "groq/llama-3.3-70b-versatile"
    llm_api_key: str = ""
    llm_timeout_seconds: float = 30.0

    # --- Cache policy ---
    similarity_threshold: float = 0.85
    revalidation_min_confidence: float = 0.7
    default_ttl_seconds: int = 86400  # 24h

    # --- Embeddings ---
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    # --- Revalidation ---
    cross_encoder_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # --- Security ---
    # Format: "raw_key1:tenant_id1:tenant_name1,raw_key2:tenant_id2:tenant_name2"
    # En production, préférer un vrai store (DB) plutôt que cette variable simple.
    api_keys_config: str = ""

    # --- Observability ---
    log_level: str = "INFO"


def get_settings() -> Settings:
    return Settings()
