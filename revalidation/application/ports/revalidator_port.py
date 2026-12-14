"""Port abstrait : contrat pour le mécanisme de revalidation (niveau 2 anti-faux-positifs)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from revalidation.entities.validation_result import ValidationResult


class RevalidatorPort(ABC):
    """Interface pour un revalidateur de similarité (cross-encoder en pratique).

    Appelé uniquement après que le niveau 1 (entity_guard) a laissé passer
    un candidat -> confirmation fine avant de servir une réponse en cache.
    """

    @abstractmethod
    async def validate(
        self, question_text: str, candidate_question_text: str, min_confidence: float = 0.7
    ) -> ValidationResult:
        raise NotImplementedError


class RevalidatorUnavailableError(Exception):
    """Levée si le modèle de revalidation est injoignable/indisponible.
    Politique par défaut : en cas d'indisponibilité, on est conservateur
    et on traite comme un MISS plutôt que de servir un cache non revalidé.
    """
