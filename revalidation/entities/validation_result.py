"""Entité métier : résultat de la revalidation d'une paire de questions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ValidationResult:
    """Résultat du cross-encoder confirmant (ou non) que deux questions
    ont réellement la même intention, au-delà du score de similarité brut.
    """

    is_valid: bool
    confidence: float  # 0.0 - 1.0
    reason: str = ""
