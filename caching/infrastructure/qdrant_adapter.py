"""Adapter concret : Qdrant comme backend de recherche vectorielle.

Toute erreur réseau/Qdrant est convertie en VectorStoreUnavailableError pour
que le domaine (cache_policy) puisse appliquer son fallback sans connaître
les détails de Qdrant.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime

from caching.application.ports.vector_store_port import (
    VectorStorePort,
    VectorStoreUnavailableError,
)
from caching.entities.cached_answer import CachedAnswer
from caching.entities.question import CriticalEntities

logger = logging.getLogger("semantic_gateway.caching.qdrant")


@dataclass
class _Match:
    answer: CachedAnswer
    score: float


class QdrantVectorStoreAdapter(VectorStorePort):
    """Implémentation Qdrant du port VectorStorePort.

    Nécessite `qdrant-client` installé. Le client est injecté (ou construit
    lazily) pour rester testable sans connexion réelle.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6333,
        collection_name: str = "semantic_cache",
        timeout_seconds: float = 3.0,
        max_retries: int = 2,
        client=None,
    ) -> None:
        self._host = host
        self._port = port
        self._collection_name = collection_name
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._client = client  # injectable pour les tests

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            from qdrant_client import QdrantClient  # import local: dépendance optionnelle
        except ImportError as exc:  # pragma: no cover
            raise VectorStoreUnavailableError(
                "qdrant-client is not installed"
            ) from exc
        self._client = QdrantClient(host=self._host, port=self._port, timeout=self._timeout_seconds)
        return self._client

    async def _with_retry(self, coro_factory):
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(coro_factory), timeout=self._timeout_seconds
                )
            except Exception as exc:  # noqa: BLE001 - on normalise toute erreur externe
                last_exc = exc
                if attempt < self._max_retries:
                    backoff = 0.2 * (2**attempt)
                    logger.warning(
                        "Qdrant call failed (attempt %d/%d): %s. Retrying in %.1fs",
                        attempt + 1,
                        self._max_retries + 1,
                        exc,
                        backoff,
                    )
                    await asyncio.sleep(backoff)
        raise VectorStoreUnavailableError(str(last_exc)) from last_exc

    async def search(self, embedding: list[float], tenant_id: str, top_k: int = 3):
        client = self._get_client()

        def _do_search():
            from qdrant_client.models import FieldCondition, Filter, MatchValue

            return client.query_points(
                collection_name=self._collection_name,
                query=embedding,
                query_filter=Filter(
                    must=[FieldCondition(key="tenant_id", match=MatchValue(value=tenant_id))]
                ),
                limit=top_k,
            ).points

        results = await self._with_retry(_do_search)
        matches: list[_Match] = []
        for point in results:
            payload = point.payload or {}
            answer = CachedAnswer(
                id=str(point.id),
                question_text=payload.get("question_text", ""),
                answer_text=payload.get("answer_text", ""),
                tenant_id=payload.get("tenant_id", tenant_id),
                critical_entities=CriticalEntities(
                    dates=frozenset(payload.get("entity_dates", [])),
                    amounts=frozenset(payload.get("entity_amounts", [])),
                    periods=frozenset(payload.get("entity_periods", [])),
                    identifiers=frozenset(payload.get("entity_identifiers", [])),
                ),
                created_at=datetime.fromisoformat(payload["created_at"]),
                ttl_seconds=payload.get("ttl_seconds", 86400),
                llm_provider=payload.get("llm_provider", "unknown"),
                llm_model=payload.get("llm_model", "unknown"),
            )
            matches.append(_Match(answer=answer, score=point.score))
        return matches

    async def upsert(self, embedding: list[float], answer: CachedAnswer) -> None:
        client = self._get_client()

        def _do_upsert():
            from qdrant_client.models import PointStruct

            client.upsert(
                collection_name=self._collection_name,
                points=[
                    PointStruct(
                        id=answer.id,
                        vector=embedding,
                        payload={
                            "question_text": answer.question_text,
                            "answer_text": answer.answer_text,
                            "tenant_id": answer.tenant_id,
                            "entity_dates": list(answer.critical_entities.dates),
                            "entity_amounts": list(answer.critical_entities.amounts),
                            "entity_periods": list(answer.critical_entities.periods),
                            "entity_identifiers": list(answer.critical_entities.identifiers),
                            "created_at": answer.created_at.isoformat(),
                            "ttl_seconds": answer.ttl_seconds,
                            "llm_provider": answer.llm_provider,
                            "llm_model": answer.llm_model,
                        },
                    )
                ],
            )

        await self._with_retry(_do_upsert)

    async def delete(self, answer_id: str, tenant_id: str) -> bool:
        client = self._get_client()

        def _do_delete():
            client.delete(collection_name=self._collection_name, points_selector=[answer_id])
            return True

        return await self._with_retry(_do_delete)

    async def health_check(self) -> bool:
        try:
            client = self._get_client()
            await asyncio.wait_for(
                asyncio.to_thread(client.get_collections), timeout=self._timeout_seconds
            )
            return True
        except Exception:  # noqa: BLE001
            return False