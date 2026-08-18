"""Tests d'intégration RedisExactStoreAdapter : nécessitent une instance Redis
réelle (docker-compose up redis). Marqués séparément des tests unitaires
car ils touchent le réseau et ne doivent pas tourner à chaque sauvegarde.

Lancer: pytest tests/integration -v (avec Redis démarré sur localhost:6379)
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from caching.entities.cached_answer import CachedAnswer
from caching.entities.question import CriticalEntities
from caching.infrastructure.redis_adapter import RedisExactStoreAdapter

pytestmark = pytest.mark.integration


@pytest.fixture
async def redis_adapter():
    adapter = RedisExactStoreAdapter(url="redis://localhost:6379/0")
    healthy = await adapter.health_check()
    if not healthy:
        pytest.skip("Redis not reachable on localhost:6379 - run docker-compose up redis")
    yield adapter


async def test_set_and_get_roundtrip(redis_adapter):
    answer = CachedAnswer(
        id="test-integration-1",
        question_text="quel est le tarif en 2023",
        answer_text="Le tarif 2023 est de 100 euros",
        tenant_id="test-tenant",
        critical_entities=CriticalEntities(dates=frozenset({"2023"})),
        created_at=datetime.now(timezone.utc),
        ttl_seconds=60,
        llm_provider="test",
        llm_model="test-model",
    )

    await redis_adapter.set("quel est le tarif en 2023", answer)
    retrieved = await redis_adapter.get("quel est le tarif en 2023", "test-tenant")

    assert retrieved is not None
    assert retrieved.answer_text == "Le tarif 2023 est de 100 euros"

    # cleanup
    await redis_adapter.delete(answer.id, "test-tenant")


async def test_get_missing_key_returns_none(redis_adapter):
    result = await redis_adapter.get("question jamais posée xyz123", "test-tenant")
    assert result is None
