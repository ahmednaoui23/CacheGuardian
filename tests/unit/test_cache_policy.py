"""Tests unitaires de CachePolicy, avec des faux adapters (in-memory) pour
rester rapide et sans dépendance externe.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import pytest

from caching.application.cache_policy import CachePolicy
from caching.application.ports.exact_store_port import ExactStorePort
from caching.application.ports.vector_store_port import VectorStorePort
from caching.entities.cache_decision import CacheDecisionType
from caching.entities.cached_answer import CachedAnswer
from caching.entities.question import CriticalEntities, Question


@dataclass
class _FakeMatch:
    answer: CachedAnswer
    score: float


class FakeExactStore(ExactStorePort):
    def __init__(self):
        self._store: dict[str, CachedAnswer] = {}

    async def get(self, normalized_question, tenant_id):
        return self._store.get(f"{tenant_id}:{normalized_question}")

    async def set(self, normalized_question, answer):
        self._store[f"{answer.tenant_id}:{normalized_question}"] = answer

    async def delete(self, answer_id, tenant_id):
        return True

    async def health_check(self):
        return True


class FakeVectorStore(VectorStorePort):
    def __init__(self, matches: list[_FakeMatch] | None = None):
        self._matches = matches or []

    async def search(self, embedding, tenant_id, top_k=3):
        return self._matches

    async def upsert(self, embedding, answer):
        pass

    async def delete(self, answer_id, tenant_id):
        return True

    async def health_check(self):
        return True


def _make_answer(question_text: str, entities: CriticalEntities) -> CachedAnswer:
    return CachedAnswer(
        id="ans-1",
        question_text=question_text,
        answer_text="La réponse en cache",
        tenant_id="tenant-1",
        critical_entities=entities,
        created_at=datetime.now(timezone.utc),
        ttl_seconds=86400,
        llm_provider="groq",
        llm_model="llama-3.3-70b",
    )


async def _fake_embedder(text: str) -> list[float]:
    return [0.1, 0.2, 0.3]


@pytest.mark.asyncio
async def test_exact_match_returns_hit_directly():
    exact_store = FakeExactStore()
    answer = _make_answer("quel est le tarif", CriticalEntities())
    await exact_store.set("quel est le tarif", answer)

    policy = CachePolicy(exact_store, FakeVectorStore(), embedder=_fake_embedder)
    question = Question(text="quel est le tarif", tenant_id="tenant-1")

    decision = await policy.evaluate(question)

    assert decision.decision == CacheDecisionType.EXACT_HIT
    assert decision.should_serve_cache


@pytest.mark.asyncio
async def test_semantic_match_with_matching_entities_is_accepted():
    cached_entities = CriticalEntities(dates=frozenset({"2023"}))
    answer = _make_answer("tarif en 2023", cached_entities)
    vector_store = FakeVectorStore(matches=[_FakeMatch(answer=answer, score=0.9)])

    policy = CachePolicy(
        FakeExactStore(), vector_store, similarity_threshold=0.8, embedder=_fake_embedder
    )
    question = Question(text="quel est le tarif en 2023", tenant_id="tenant-1")

    decision = await policy.evaluate(question)

    assert decision.decision == CacheDecisionType.SEMANTIC_HIT


@pytest.mark.asyncio
async def test_semantic_match_with_mismatched_entities_is_rejected():
    """Le scénario clé : score de similarité élevé, mais années différentes -> rejet."""
    cached_entities = CriticalEntities(dates=frozenset({"2023"}))
    answer = _make_answer("tarif en 2023", cached_entities)
    vector_store = FakeVectorStore(matches=[_FakeMatch(answer=answer, score=0.95)])

    policy = CachePolicy(
        FakeExactStore(), vector_store, similarity_threshold=0.8, embedder=_fake_embedder
    )
    question = Question(text="quel est le tarif en 2024", tenant_id="tenant-1")

    decision = await policy.evaluate(question)

    assert decision.decision == CacheDecisionType.MISS


@pytest.mark.asyncio
async def test_low_similarity_score_is_ignored():
    cached_entities = CriticalEntities()
    answer = _make_answer("question sans rapport", cached_entities)
    vector_store = FakeVectorStore(matches=[_FakeMatch(answer=answer, score=0.3)])

    policy = CachePolicy(
        FakeExactStore(), vector_store, similarity_threshold=0.8, embedder=_fake_embedder
    )
    question = Question(text="quel est le tarif", tenant_id="tenant-1")

    decision = await policy.evaluate(question)

    assert decision.decision == CacheDecisionType.MISS


@pytest.mark.asyncio
async def test_no_matches_returns_miss():
    policy = CachePolicy(FakeExactStore(), FakeVectorStore(), embedder=_fake_embedder)
    question = Question(text="une question jamais posée", tenant_id="tenant-1")

    decision = await policy.evaluate(question)

    assert decision.decision == CacheDecisionType.MISS
    assert decision.answer is None
