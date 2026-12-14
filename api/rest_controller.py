"""Point d'entrée HTTP : /ask, /stats, /health.

Aucune logique métier ici : on enchaîne cache -> revalidation -> LLM.
"""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request

from api.schemas import AskRequest, AskResponse, StatsResponse
from caching.entities.cached_answer import CachedAnswer
from caching.entities.question import Question
from llm_gateway.application.ports.llm_port import LLMUnavailableError

router = APIRouter()


@router.get("/health")
async def health(request: Request):
    state = request.app.state
    checks = {
        "vector_store": await state.vector_store.health_check(),
        "exact_store": await state.exact_store.health_check(),
    }
    return {"status": "ok" if all(checks.values()) else "degraded", "checks": checks}


@router.post("/ask", response_model=AskResponse)
async def ask(payload: AskRequest, request: Request):
    state = request.app.state
    stats = state.stats
    trace_id = str(uuid.uuid4())
    start = time.monotonic()

    text = payload.question.strip()
    if not text:
        raise HTTPException(status_code=422, detail="question cannot be empty")

    question = Question(text=text, tenant_id=state.tenant_id)
    stats["requests"] += 1

    # Étapes 1-3 : exact match, recherche sémantique, garde-fou d'entités
    decision = await state.cache_policy.evaluate(question)

    # Étape 4 : revalidation cross-encoder (uniquement pour un hit sémantique)
    revalidation_score = None
    serve_cache = decision.should_serve_cache
    if serve_cache and decision.decision.value == "semantic_hit":
        validation = await state.revalidation_service.confirm_match(
            question.text, decision.answer.question_text
        )
        revalidation_score = validation.confidence
        if not validation.is_valid:
            serve_cache = False
            stats["rejected_by_revalidation"] += 1

    if serve_cache:
        stats["hits"] += 1
        answer_text = decision.answer.answer_text
        decision_label = decision.decision.value
        similarity = decision.similarity_score
    else:
        stats["misses"] += 1
        try:
            llm_response = await state.llm_router.complete(question.text, payload.model)
        except LLMUnavailableError as exc:
            stats["llm_errors"] += 1
            raise HTTPException(status_code=502, detail=f"LLM unavailable: {exc}") from exc
        answer_text = llm_response.text
        decision_label = "miss"
        similarity = None

        new_answer = CachedAnswer(
            id=str(uuid.uuid4()),
            question_text=question.text,
            answer_text=answer_text,
            tenant_id=state.tenant_id,
            critical_entities=state.cache_policy.build_critical_entities(question.text),
            created_at=datetime.now(UTC),
            ttl_seconds=state.default_ttl_seconds,
            llm_provider=llm_response.provider,
            llm_model=llm_response.model,
        )
        try:  # un échec d'écriture cache ne doit jamais faire échouer la requête
            await state.exact_store.set(question.normalized_text(), new_answer)
            embedding = await state.embedder(question.text)
            await state.vector_store.upsert(embedding, new_answer)
        except Exception:  # noqa: BLE001
            stats["cache_write_errors"] += 1

    latency_ms = (time.monotonic() - start) * 1000
    stats["latency_ms_total"] += latency_ms
    return AskResponse(
        answer=answer_text,
        cache_hit=serve_cache,
        decision=decision_label,
        similarity_score=similarity,
        revalidation_score=revalidation_score,
        trace_id=trace_id,
        latency_ms=round(latency_ms, 2),
    )


@router.get("/stats", response_model=StatsResponse)
async def get_stats(request: Request):
    stats = request.app.state.stats
    n = stats["requests"]
    return StatsResponse(
        requests=n,
        hit_rate=round(stats["hits"] / n, 3) if n else 0.0,
        avg_latency_ms=round(stats["latency_ms_total"] / n, 2) if n else 0.0,
        counters={k: v for k, v in stats.items() if k != "latency_ms_total"},
    )
