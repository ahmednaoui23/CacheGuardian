"""Schémas Pydantic : contrat d'entrée/sortie de l'API REST."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    model: str | None = Field(default=None, max_length=200)


class AskResponse(BaseModel):
    answer: str
    cache_hit: bool
    decision: str
    similarity_score: float | None = None
    revalidation_score: float | None = None
    trace_id: str
    latency_ms: float


class StatsResponse(BaseModel):
    requests: int
    hit_rate: float
    avg_latency_ms: float
    counters: dict
