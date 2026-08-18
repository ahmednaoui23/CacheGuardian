"""Composition root : assemble tous les modules et démarre l'application FastAPI.

C'est le SEUL endroit du projet où toutes les couches (domaine + infra) se
rencontrent. Aucun autre module n'importe d'implémentation concrète d'un
autre module — tout passe par les ports.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI

from api.middleware.auth_middleware import AuthMiddleware
from api.middleware.error_handler import ErrorHandlerMiddleware
from api.middleware.trace_middleware import TraceMiddleware
from api.rest_controller import router
from caching.application.cache_policy import CachePolicy
from caching.infrastructure.qdrant_adapter import QdrantVectorStoreAdapter
from caching.infrastructure.redis_adapter import RedisExactStoreAdapter
from config.settings import get_settings
from llm_gateway.application.llm_router import LLMRouter
from llm_gateway.infrastructure.litellm_adapter import LiteLLMAdapter
from observability.application.metrics_service import MetricsService
from observability.infrastructure.structured_logger import configure_structured_logging
from revalidation.application.revalidation_service import RevalidationService
from revalidation.infrastructure.cross_encoder_adapter import CrossEncoderRevalidatorAdapter
from security.application.auth_service import AuthService, hash_api_key
from security.entities.tenant import Tenant


def _parse_api_keys(config: str) -> dict[str, Tenant]:
    """Parse `api_keys_config` en dict {hash_de_la_clé: Tenant}."""
    tenants: dict[str, Tenant] = {}
    if not config:
        return tenants
    for entry in config.split(","):
        parts = entry.strip().split(":")
        if len(parts) != 3:
            continue
        raw_key, tenant_id, tenant_name = parts
        tenants[hash_api_key(raw_key)] = Tenant(
            id=tenant_id, api_key_hash=hash_api_key(raw_key), name=tenant_name
        )
    return tenants


async def _default_embedder(text: str) -> list[float]:
    """Embedder par défaut basé sur sentence-transformers, chargé lazily."""
    import asyncio

    def _encode():
        from sentence_transformers import SentenceTransformer

        if not hasattr(_default_embedder, "_model"):
            settings = get_settings()
            _default_embedder._model = SentenceTransformer(settings.embedding_model)
        return _default_embedder._model.encode(text).tolist()

    return await asyncio.to_thread(_encode)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_structured_logging(level=getattr(logging, settings.log_level.upper(), logging.INFO))

    app = FastAPI(title="Semantic Gateway", version="0.1.0")

    # --- Infrastructure ---
    vector_store = QdrantVectorStoreAdapter(
        host=settings.qdrant_host,
        port=settings.qdrant_port,
        collection_name=settings.qdrant_collection,
    )
    exact_store = RedisExactStoreAdapter(url=settings.redis_url)
    revalidator = CrossEncoderRevalidatorAdapter(model_name=settings.cross_encoder_model)
    llm_provider = LiteLLMAdapter(
        default_model=settings.llm_default_model,
        api_key=settings.llm_api_key or None,
        timeout_seconds=settings.llm_timeout_seconds,
    )

    # --- Application (domaine, orchestration) ---
    cache_policy = CachePolicy(
        exact_store=exact_store,
        vector_store=vector_store,
        similarity_threshold=settings.similarity_threshold,
        embedder=_default_embedder,
    )
    revalidation_service = RevalidationService(
        revalidator=revalidator, min_confidence=settings.revalidation_min_confidence
    )
    llm_router = LLMRouter(providers=[llm_provider])
    auth_service = AuthService(tenants_by_key_hash=_parse_api_keys(settings.api_keys_config))
    metrics_service = MetricsService()

    # --- Injection dans app.state (accessible depuis les routes) ---
    app.state.vector_store = vector_store
    app.state.exact_store = exact_store
    app.state.cache_policy = cache_policy
    app.state.revalidation_service = revalidation_service
    app.state.llm_router = llm_router
    app.state.metrics_service = metrics_service
    app.state.embedder = _default_embedder
    app.state.default_ttl_seconds = settings.default_ttl_seconds

    # --- Middlewares (ordre important : trace -> error -> auth) ---
    app.add_middleware(AuthMiddleware, auth_service=auth_service)
    app.add_middleware(ErrorHandlerMiddleware)
    app.add_middleware(TraceMiddleware)

    app.include_router(router)

    @app.on_event("startup")
    async def _ensure_qdrant_collection() -> None:
        """Crée la collection Qdrant au démarrage si elle n'existe pas encore."""
        try:
            client = vector_store._get_client()
            if not client.collection_exists(settings.qdrant_collection):
                from qdrant_client.models import Distance, VectorParams

                # all-MiniLM-L6-v2 produit des embeddings de dimension 384
                client.create_collection(
                    collection_name=settings.qdrant_collection,
                    vectors_config=VectorParams(size=384, distance=Distance.COSINE),
                )
                logging.getLogger("semantic_gateway.startup").info(
                    "Created Qdrant collection '%s'", settings.qdrant_collection
                )
        except Exception as exc:  # noqa: BLE001
            logging.getLogger("semantic_gateway.startup").warning(
                "Could not ensure Qdrant collection at startup: %s", exc
            )

    return app


app = create_app()