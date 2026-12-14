"""Service applicatif orchestrant la revalidation (niveau 2 anti-faux-positifs)."""

from __future__ import annotations

import logging

from revalidation.application.ports.revalidator_port import (
    RevalidatorPort,
    RevalidatorUnavailableError,
)
from revalidation.entities.validation_result import ValidationResult

logger = logging.getLogger("semantic_gateway.revalidation")


class RevalidationService:
    """Confirme qu'une correspondance sémantique candidate est réellement
    la même intention, au-delà du score cosinus brut.
    """

    def __init__(self, revalidator: RevalidatorPort, min_confidence: float = 0.7) -> None:
        self._revalidator = revalidator
        self._min_confidence = min_confidence

    async def confirm_match(
        self, question_text: str, candidate_question_text: str
    ) -> ValidationResult:
        try:
            return await self._revalidator.validate(
                question_text, candidate_question_text, self._min_confidence
            )
        except RevalidatorUnavailableError as exc:
            # Politique conservatrice : si le revalidateur est down, on refuse
            # le hit plutôt que de servir une réponse non confirmée.
            logger.warning("Revalidator unavailable, rejecting cache hit as precaution: %s", exc)
            return ValidationResult(
                is_valid=False, confidence=0.0, reason="revalidator_unavailable"
            )
