"""Port abstrait : contrat que doit respecter tout backend de recherche vectorielle."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol

from caching.entities.cached_answer import CachedAnswer


class SemanticMatch(Protocol):
    answer: CachedAnswer
    score: float


class VectorStorePort(ABC):
    """Interface que doit implémenter tout adapter de base vectorielle
    (Qdrant, pgvector, Weaviate...). Le domaine ne connaît que ce contrat.
    """

    @abstractmethod
    async def search(
        self, embedding: list[float], tenant_id: str, top_k: int = 3
    ) -> list[SemanticMatch]:
        """Retourne les k réponses en cache les plus proches sémantiquement,
        scopées au tenant. Doit lever VectorStoreUnavailableError si le
        backend est injoignable (pas d'exception brute non gérée).
        """
        raise NotImplementedError

    @abstractmethod
    async def upsert(self, embedding: list[float], answer: CachedAnswer) -> None:
        raise NotImplementedError

    @abstractmethod
    async def delete(self, answer_id: str, tenant_id: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def health_check(self) -> bool:
        raise NotImplementedError


class VectorStoreUnavailableError(Exception):
    """Levée quand le backend vectoriel est injoignable. Le domaine doit
    intercepter cette exception et appliquer le fallback (ignorer le cache).
    """
