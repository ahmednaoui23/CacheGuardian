"""Entité métier : une réponse mise en cache, avec ses métadonnées de fraîcheur."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from caching.entities.question import CriticalEntities


@dataclass(frozen=True)
class CachedAnswer:
    """Une réponse stockée en cache, liée à la question d'origine et à ses entités critiques."""

    id: str
    question_text: str
    answer_text: str
    tenant_id: str
    critical_entities: CriticalEntities
    created_at: datetime
    ttl_seconds: int
    llm_provider: str
    llm_model: str

    def is_expired(self, now: datetime | None = None) -> bool:
        now = now or datetime.now(timezone.utc)
        expires_at = self.created_at + timedelta(seconds=self.ttl_seconds)
        return now >= expires_at

    def age_seconds(self, now: datetime | None = None) -> float:
        now = now or datetime.now(timezone.utc)
        return (now - self.created_at).total_seconds()
