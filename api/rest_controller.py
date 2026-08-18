"""Point d'entrée HTTP : expose /ask, /stats, /cache/{id}, /health, /metrics.

Ce module assemble (composition) les services des différents modules
métier ; il ne contient aucune logique métier lui-même.
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

from api.schemas import (
    AskRequest,
    AskResponse,
    DeleteCacheResponse,
    StatsResponse,
)
from caching.entities.cached_answer import CachedAnswer
from caching.entities.question import Question
from observability.infrastructure.prometheus_exporter import render_prometheus
from security.application.input_validator import validate_question_text

router = APIRouter()


@router.get("/health")
async def health(request: Request):
    app_state = request.app.state
    checks = {
        "vector_store": await app_state.vector_store.health_check(),
        "exact_store": await app_state.exact_store.health_check(),
    }
    healthy = all(checks.values())
    return {"status": "ok" if healthy else "degraded", "checks": checks}


@router.get("/metrics", response_class=PlainTextResponse)
async def metrics(request: Request):
    return render_prometheus(request.app.state.metrics_service)


@router.post("/ask", response_model=AskResponse)
async def ask(payload: AskRequest, request: Request):
    app_state = request.app.state
    trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))
    tenant = request.state.tenant  # injecté par AuthMiddleware

    cleaned_text = validate_question_text(payload.question)
    start = time.monotonic()

    question = Question(text=cleaned_text, tenant_id=tenant.id)
    app_state.metrics_service.increment("cache_evaluations_total")

    decision = await app_state.cache_policy.evaluate(question)

    revalidation_score = None
    final_decision = decision

    if decision.should_serve_cache and app_state.revalidation_service is not None:
        validation = await app_state.revalidation_service.confirm_match(
            question.text, decision.answer.question_text
        )
        revalidation_score = validation.confidence
        if not validation.is_valid:
            final_decision = None  # traité comme miss ci-dessous

    if final_decision is not None and final_decision.should_serve_cache:
        app_state.metrics_service.increment("cache_hits_total")
        answer_text = final_decision.answer.answer_text
        cache_hit = True
        decision_label = final_decision.decision.value
        similarity = final_decision.similarity_score
    else:
        app_state.metrics_service.increment("cache_misses_total")
        llm_response = await app_state.llm_router.complete(question.text, payload.model)
        answer_text = llm_response.text
        cache_hit = False
        decision_label = "miss"
        similarity = None

        # Stocke la nouvelle réponse pour les futures requêtes similaires
        new_answer = CachedAnswer(
            id=str(uuid.uuid4()),
            question_text=question.text,
            answer_text=answer_text,
            tenant_id=tenant.id,
            critical_entities=question.critical_entities
            or app_state.cache_policy.build_critical_entities(question.text),
            created_at=datetime.now(timezone.utc),
            ttl_seconds=app_state.default_ttl_seconds,
            llm_provider=llm_response.provider,
            llm_model=llm_response.model,
        )
        try:
            await app_state.exact_store.set(question.normalized_text(), new_answer)
            if app_state.embedder is not None:
                embedding = await app_state.embedder(question.text)
                await app_state.vector_store.upsert(embedding, new_answer)
        except Exception:  # noqa: BLE001
            # L'échec de l'écriture cache ne doit jamais faire échouer la requête utilisateur
            pass

    latency_ms = (time.monotonic() - start) * 1000
    app_state.metrics_service.record_latency(latency_ms)

    return AskResponse(
        answer=answer_text,
        cache_hit=cache_hit,
        decision=decision_label,
        similarity_score=similarity,
        revalidation_score=revalidation_score,
        trace_id=trace_id,
        latency_ms=round(latency_ms, 2),
    )


@router.get("/stats", response_model=StatsResponse)
async def stats(request: Request):
    snapshot = request.app.state.metrics_service.snapshot()
    return StatsResponse(**snapshot)


@router.delete("/cache/{answer_id}", response_model=DeleteCacheResponse)
async def delete_cache_entry(answer_id: str, request: Request):
    app_state = request.app.state
    tenant = request.state.tenant
    deleted_vector = await app_state.vector_store.delete(answer_id, tenant.id)
    deleted_exact = await app_state.exact_store.delete(answer_id, tenant.id)
    return DeleteCacheResponse(deleted=deleted_vector or deleted_exact, id=answer_id)
