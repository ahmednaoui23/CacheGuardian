"""Entité métier : la décision finale prise par le moteur de cache."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from caching.entities.cached_answer import CachedAnswer


class CacheDecisionType(str, Enum):
    EXACT_HIT = "exact_hit"           # cache exact-match : réponse directe
    SEMANTIC_HIT = "semantic_hit"     # similarité + entités + revalidation OK
    REJECTED_ENTITY_MISMATCH = "rejected_entity_mismatch"  # entités critiques différentes
    REJECTED_REVALIDATION = "rejected_revalidation"        # cross-encoder a infirmé
    REJECTED_LOW_SIMILARITY = "rejected_low_similarity"
    MISS = "miss"                     # rien trouvé
    ERROR_FALLBACK = "error_fallback"  # storage down -> on ignore le cache


@dataclass(frozen=True)
class CacheDecision:
    """Résultat de l'évaluation d'une question par la politique de cache."""

    decision: CacheDecisionType
    answer: CachedAnswer | None
    similarity_score: float | None = None
    revalidation_score: float | None = None
    reason: str = ""

    @property
    def should_serve_cache(self) -> bool:
        return self.decision in (CacheDecisionType.EXACT_HIT, CacheDecisionType.SEMANTIC_HIT)
