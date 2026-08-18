"""Validation stricte des entrées utilisateur, avant tout traitement métier."""
from __future__ import annotations

MAX_QUESTION_LENGTH = 4000
MIN_QUESTION_LENGTH = 1


class InputValidationError(Exception):
    """Levée quand l'input utilisateur ne respecte pas les contraintes."""


def validate_question_text(text: str) -> str:
    """Valide et retourne le texte nettoyé, ou lève InputValidationError.

    Ne fait jamais confiance à l'input brut : longueur, présence de contenu
    réel après nettoyage, caractères de contrôle.
    """
    if text is None:
        raise InputValidationError("question text is required")

    cleaned = text.strip()

    if len(cleaned) < MIN_QUESTION_LENGTH:
        raise InputValidationError("question text cannot be empty")

    if len(cleaned) > MAX_QUESTION_LENGTH:
        raise InputValidationError(
            f"question text exceeds maximum length of {MAX_QUESTION_LENGTH} characters"
        )

    # Rejette les caractères de contrôle non imprimables (hors \n, \t)
    if any(ord(c) < 32 and c not in "\n\t" for c in cleaned):
        raise InputValidationError("question text contains invalid control characters")

    return cleaned


def validate_tenant_id(tenant_id: str) -> str:
    if not tenant_id or not tenant_id.strip():
        raise InputValidationError("tenant_id is required")
    cleaned = tenant_id.strip()
    if len(cleaned) > 128:
        raise InputValidationError("tenant_id exceeds maximum length")
    if not cleaned.replace("-", "").replace("_", "").isalnum():
        raise InputValidationError("tenant_id contains invalid characters")
    return cleaned
