"""Entité métier : une question posée par un client, avec ses entités critiques extraites."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class CriticalEntities:
    """Éléments qui changent le sens d'une question et ne doivent jamais être ignorés
    par un simple score de similarité (dates, montants, périodes, identifiants).
    """

    dates: frozenset[str] = field(default_factory=frozenset)
    amounts: frozenset[str] = field(default_factory=frozenset)
    periods: frozenset[str] = field(default_factory=frozenset)
    identifiers: frozenset[str] = field(default_factory=frozenset)

    def is_empty(self) -> bool:
        return not (self.dates or self.amounts or self.periods or self.identifiers)

    def matches(self, other: "CriticalEntities") -> bool:
        """Deux jeux d'entités critiques ne "matchent" que s'ils sont strictement égaux.

        Si l'un des deux jeux est vide et l'autre non, on considère qu'il n'y a pas
        assez d'information pour garantir la correspondance -> pas de match.
        """
        if self.is_empty() and other.is_empty():
            return True
        return (
            self.dates == other.dates
            and self.amounts == other.amounts
            and self.periods == other.periods
            and self.identifiers == other.identifiers
        )


@dataclass(frozen=True)
class Question:
    """Une question entrante, avant ou après extraction d'entités."""

    text: str
    tenant_id: str
    asked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    critical_entities: CriticalEntities = field(default_factory=CriticalEntities)

    def __post_init__(self) -> None:
        if not self.text or not self.text.strip():
            raise ValueError("Question text cannot be empty")
        if not self.tenant_id or not self.tenant_id.strip():
            raise ValueError("tenant_id is required for cache isolation")

    def normalized_text(self) -> str:
        return " ".join(self.text.strip().lower().split())
