"""Tests d'intégration QdrantVectorStoreAdapter : nécessitent une instance
Qdrant réelle (docker-compose up qdrant).

Lancer: pytest tests/integration -v (avec Qdrant démarré sur localhost:6333)
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from caching.entities.cached_answer import CachedAnswer
from caching.entities.question import CriticalEntities
from caching.infrastructure.qdrant_adapter import QdrantVectorStoreAdapter

pytestmark = pytest.mark.integration

_COLLECTION = "test_semantic_cache_integration"
_VECTOR_SIZE = 3


@pytest.fixture
async def qdrant_adapter():
    adapter = QdrantVectorStoreAdapter(
        host="localhost", port=6333, collection_name=_COLLECTION
    )
    healthy = await adapter.health_check()
    if not healthy:
        pytest.skip("Qdrant not reachable on localhost:6333 - run docker-compose up qdrant")

    client = adapter._get_client()
    from qdrant_client.models import Distance, VectorParams

    if not client.collection_exists(_COLLECTION):
        client.create_collection(
            collection_name=_COLLECTION,
            vectors_config=VectorParams(size=_VECTOR_SIZE, distance=Distance.COSINE),
        )
    yield adapter
    client.delete_collection(_COLLECTION)


async def test_upsert_and_search_roundtrip(qdrant_adapter):
    answer = CachedAnswer(
        id="11111111-1111-1111-1111-111111111111",
        question_text="quel est le tarif en 2023",
        answer_text="Le tarif 2023 est de 100 euros",
        tenant_id="test-tenant",
        critical_entities=CriticalEntities(dates=frozenset({"2023"})),
        created_at=datetime.now(timezone.utc),
        ttl_seconds=60,
        llm_provider="test",
        llm_model="test-model",
    )

    await qdrant_adapter.upsert([0.1, 0.2, 0.3], answer)
    results = await qdrant_adapter.search([0.1, 0.2, 0.31], tenant_id="test-tenant", top_k=1)

    assert len(results) == 1
    assert results[0].answer.answer_text == "Le tarif 2023 est de 100 euros"
    assert results[0].score > 0.9
