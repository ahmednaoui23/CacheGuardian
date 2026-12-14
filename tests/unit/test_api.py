"""API tests with in-memory fakes: no Docker, no models, no network."""

from __future__ import annotations

from collections import Counter

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.rest_controller import router
from caching.application.cache_policy import CachePolicy
from caching.application.ports.exact_store_port import ExactStorePort
from caching.application.ports.vector_store_port import VectorStorePort
from llm_gateway.application.ports.llm_port import LLMUnavailableError
from llm_gateway.entities.llm_response import LLMResponse
from revalidation.entities.validation_result import ValidationResult


class FakeExact(ExactStorePort):
    def __init__(self):
        self.d = {}

    async def get(self, q, tenant_id):
        return self.d.get((tenant_id, q))

    async def set(self, q, answer):
        self.d[(answer.tenant_id, q)] = answer

    async def delete(self, answer_id, tenant_id):
        return True

    async def health_check(self):
        return True


class _Match:
    def __init__(self, answer, score):
        self.answer, self.score = answer, score


class FakeVectors(VectorStorePort):
    """Returns every stored answer as a very similar candidate (worst case for a cache)."""

    def __init__(self):
        self.items = []

    async def search(self, embedding, tenant_id, top_k=3):
        return [_Match(a, 0.99) for a in self.items if a.tenant_id == tenant_id]

    async def upsert(self, embedding, answer):
        self.items.append(answer)

    async def delete(self, answer_id, tenant_id):
        return True

    async def health_check(self):
        return True


class FakeLLM:
    def __init__(self, fail=False):
        self.calls, self.fail = 0, fail

    async def complete(self, prompt, model=None):
        self.calls += 1
        if self.fail:
            raise LLMUnavailableError("down")
        return LLMResponse(text=f"answer: {prompt}", provider="fake", model="fake-1")


class FakeReval:
    def __init__(self, valid=True):
        self.valid = valid

    async def confirm_match(self, a, b):
        return ValidationResult(
            is_valid=self.valid, confidence=0.95 if self.valid else 0.1, reason="x"
        )


async def fake_embedder(text):
    return [0.0]


def make_client(llm=None, reval=None):
    app = FastAPI()
    app.include_router(router)
    exact, vectors = FakeExact(), FakeVectors()
    app.state.exact_store, app.state.vector_store = exact, vectors
    app.state.cache_policy = CachePolicy(exact, vectors, 0.85, fake_embedder)
    app.state.revalidation_service = reval or FakeReval()
    app.state.llm_router = llm or FakeLLM()
    app.state.embedder = fake_embedder
    app.state.default_ttl_seconds = 3600
    app.state.tenant_id = "t1"
    app.state.stats = Counter()
    return TestClient(app), app


def ask(c, q):
    r = c.post("/ask", json={"question": q})
    assert r.status_code == 200, r.text
    return r.json()


def test_miss_then_exact_hit():
    c, _ = make_client()
    assert ask(c, "Quel est le tarif en 2023 ?")["cache_hit"] is False
    d = ask(c, "quel est le tarif en 2023 ?")
    assert d["cache_hit"] is True and d["decision"] == "exact_hit"


def test_semantic_hit_on_paraphrase_same_entities():
    c, _ = make_client()
    ask(c, "Quel est le tarif en 2023 ?")
    d = ask(c, "Le tarif de 2023 est de combien ?")
    assert d["cache_hit"] is True and d["decision"] == "semantic_hit"
    assert d["revalidation_score"] == 0.95


def test_different_year_is_never_served_from_cache():
    c, app = make_client()
    ask(c, "Quel est le tarif en 2023 ?")
    d = ask(c, "Quel est le tarif en 2024 ?")
    assert d["cache_hit"] is False and d["decision"] == "miss"
    assert app.state.llm_router.calls == 2


def test_different_order_id_is_never_served_from_cache():
    c, _ = make_client()
    ask(c, "Ma commande #4521 n'est jamais arrivée")
    assert ask(c, "Ma commande #3872 n'est jamais arrivée")["cache_hit"] is False


def test_cross_encoder_veto_falls_back_to_llm():
    c, app = make_client(reval=FakeReval(valid=False))
    ask(c, "Comment fonctionne le remboursement ?")
    d = ask(c, "Quelle est la politique de remboursement ?")
    assert d["cache_hit"] is False
    assert app.state.stats["rejected_by_revalidation"] == 1


def test_llm_down_returns_502():
    c, _ = make_client(llm=FakeLLM(fail=True))
    assert c.post("/ask", json={"question": "hello"}).status_code == 502


def test_stats_and_health():
    c, _ = make_client()
    ask(c, "hello world")
    ask(c, "hello world")
    s = c.get("/stats").json()
    assert s["requests"] == 2 and s["hit_rate"] == 0.5
    assert c.get("/health").json()["status"] == "ok"


@pytest.mark.parametrize("bad", ["", "   "])
def test_empty_question_rejected(bad):
    c, _ = make_client()
    assert c.post("/ask", json={"question": bad}).status_code == 422
