"""Port abstrait : contrat pour le cache exact-match (clé/valeur rapide)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from caching.entities.cached_answer import CachedAnswer


class ExactStorePort(ABC):
    """Interface pour un cache exact-match (Redis en pratique).
    Sert de premier niveau, avant la recherche sémantique, car quasi gratuit.
    """

    @abstractmethod
    async def get(self, normalized_question: str, tenant_id: str) -> CachedAnswer | None:
        raise NotImplementedError

    @abstractmethod
    async def set(self, normalized_question: str, answer: CachedAnswer) -> None:
        raise NotImplementedError

    @abstractmethod
    async def delete(self, answer_id: str, tenant_id: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def health_check(self) -> bool:
        raise NotImplementedError


class ExactStoreUnavailableError(Exception):
    """Levée quand le cache exact-match est injoignable."""
