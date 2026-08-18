"""Entité métier : un événement tracé pour une requête, identifié par traceId."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class TraceEvent:
    trace_id: str
    tenant_id: str
    event_type: str  # "cache_hit", "cache_miss", "llm_call", "error", ...
    details: dict = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    duration_ms: float | None = None
