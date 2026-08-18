"""Politique de cache : orchestre exact-match, recherche sémantique,
garde-fou d'entités et revalidation pour décider si une réponse en cache
peut être servie en toute confiance.

C'est le point d'entrée principal du domaine `caching`.
"""
from __future__ import annotations

import logging

from caching.application.entity_guard import extract_critical_entities
from caching.application.ports.exact_store_port import (
    ExactStorePort,
    ExactStoreUnavailableError,
)
from caching.application.ports.vector_store_port import (
    VectorStorePort,
    VectorStoreUnavailableError,
)
from caching.entities.cache_decision import CacheDecision, CacheDecisionType
from caching.entities.cached_answer import CachedAnswer
from caching.entities.question import CriticalEntities, Question

logger = logging.getLogger("semantic_gateway.caching")


class CachePolicy:
    """Cœur métier : décide si une question peut être répondue depuis le cache.

    Flux :
      1. Exact-match (Redis) -> si trouvé, hit direct
      2. Recherche sémantique (Qdrant) -> candidats par similarité
      3. Garde-fou d'entités -> rejette les candidats dont dates/montants/
         périodes/identifiants ne correspondent pas exactement
      4. Revalidation (cross-encoder) -> confirmation fine avant de servir

    Fiabilité : si Qdrant ou Redis sont indisponibles, on ne bloque jamais
    l'utilisateur -> on retombe sur un MISS (le LLM sera appelé normalement).
    """

    def __init__(
        self,
        exact_store: ExactStorePort,
        vector_store: VectorStorePort,
        similarity_threshold: float = 0.85,
        embedder=None,  # callable async: str -> list[float], injecté depuis l'infra
    ) -> None:
        self._exact_store = exact_store
        self._vector_store = vector_store
        self._similarity_threshold = similarity_threshold
        self._embedder = embedder

    async def evaluate(self, question: Question) -> CacheDecision:
        """Évalue une question et retourne la décision de cache."""
        normalized = question.normalized_text()
        question_entities = extract_critical_entities(question.text)

        # --- Niveau 0 : exact-match ---
        try:
            exact = await self._exact_store.get(normalized, question.tenant_id)
        except ExactStoreUnavailableError as exc:
            logger.warning("Exact store unavailable, falling back to semantic: %s", exc)
            exact = None

        if exact is not None and not exact.is_expired():
            return CacheDecision(
                decision=CacheDecisionType.EXACT_HIT,
                answer=exact,
                similarity_score=1.0,
                reason="exact_match",
            )

        # --- Niveau 1 : recherche sémantique ---
        if self._embedder is None:
            return CacheDecision(
                decision=CacheDecisionType.MISS, answer=None, reason="no_embedder_configured"
            )

        try:
            embedding = await self._embedder(question.text)
            matches = await self._vector_store.search(
                embedding, question.tenant_id, top_k=3
            )
        except VectorStoreUnavailableError as exc:
            logger.warning("Vector store unavailable, bypassing cache: %s", exc)
            return CacheDecision(
                decision=CacheDecisionType.ERROR_FALLBACK,
                answer=None,
                reason="vector_store_unavailable",
            )

        for match in matches:
            if match.score < self._similarity_threshold:
                continue

            if match.answer.is_expired():
                continue

            # --- Niveau 2 : garde-fou d'entités critiques ---
            if not question_entities.matches(match.answer.critical_entities):
                logger.info(
                    "Semantic candidate rejected: critical entity mismatch (score=%.3f)",
                    match.score,
                )
                continue

            # Un candidat a passé le score + les entités -> hit sémantique.
            # La revalidation cross-encoder (niveau 3) est appliquée par le
            # service appelant via RevalidationService, car elle nécessite
            # un appel externe supplémentaire optionnel selon la config.
            return CacheDecision(
                decision=CacheDecisionType.SEMANTIC_HIT,
                answer=match.answer,
                similarity_score=match.score,
                reason="semantic_match_entities_confirmed",
            )

        return CacheDecision(decision=CacheDecisionType.MISS, answer=None, reason="no_match")

    @staticmethod
    def build_critical_entities(text: str) -> CriticalEntities:
        return extract_critical_entities(text)
