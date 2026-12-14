"""Composition root : assemble les modules et démarre FastAPI.

Seul endroit où le domaine (caching, revalidation, llm_gateway) rencontre l'infrastructure
(Qdrant, Redis, sentence-transformers, LiteLLM).
"""

from __future__ import annotations

import asyncio
import logging
from collections import Counter
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.rest_controller import router
from caching.application.cache_policy import CachePolicy
from caching.infrastructure.qdrant_adapter import QdrantVectorStoreAdapter
from caching.infrastructure.redis_adapter import RedisExactStoreAdapter
from config.settings import get_settings
from llm_gateway.application.llm_router import LLMRouter
from llm_gateway.infrastructure.litellm_adapter import LiteLLMAdapter
from revalidation.application.revalidation_service import RevalidationService
from revalidation.infrastructure.cross_encoder_adapter import CrossEncoderRevalidatorAdapter

logger = logging.getLogger("semantic_gateway.startup")

_embedder_model = None


async def default_embedder(text: str) -> list[float]:
    """Embedder sentence-transformers, chargé une seule fois."""

    def _encode() -> list[float]:
        global _embedder_model
        if _embedder_model is None:
            from sentence_transformers import SentenceTransformer

            _embedder_model = SentenceTransformer(get_settings().embedding_model)
        return _embedder_model.encode(text).tolist()

    return await asyncio.to_thread(_encode)


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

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

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # 1) Collection Qdrant (MiniLM -> vecteurs de dimension 384)
        try:
            client = vector_store._get_client()
            if not client.collection_exists(settings.qdrant_collection):
                from qdrant_client.models import Distance, VectorParams

                client.create_collection(
                    collection_name=settings.qdrant_collection,
                    vectors_config=VectorParams(size=384, distance=Distance.COSINE),
                )
                logger.info("Created Qdrant collection '%s'", settings.qdrant_collection)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not ensure Qdrant collection: %s", exc)
        # 2) Charger les modèles maintenant: la première requête n'est plus lente
        try:
            await default_embedder("warmup")
            await revalidator.warmup()
            logger.info("Models loaded. Ready.")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Model warmup failed (will retry lazily): %s", exc)
        yield

    app = FastAPI(title="CacheGuardian", version="0.2.0", lifespan=lifespan)
    app.state.vector_store = vector_store
    app.state.exact_store = exact_store
    app.state.cache_policy = CachePolicy(
        exact_store=exact_store,
        vector_store=vector_store,
        similarity_threshold=settings.similarity_threshold,
        embedder=default_embedder,
    )
    app.state.revalidation_service = RevalidationService(
        revalidator=revalidator, min_confidence=settings.revalidation_min_confidence
    )
    app.state.llm_router = LLMRouter(providers=[llm_provider])
    app.state.embedder = default_embedder
    app.state.default_ttl_seconds = settings.default_ttl_seconds
    app.state.tenant_id = settings.default_tenant_id
    app.state.stats = Counter()
    app.include_router(router)
    return app


app = create_app()
