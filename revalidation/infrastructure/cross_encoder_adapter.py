"""Adapter concret : cross-encoder (sentence-transformers) pour la revalidation.

Modèle par défaut : cross-encoder/ms-marco-MiniLM-L-6-v2 (léger, rapide).
Le modèle est chargé une seule fois (lazy) et réutilisé entre les appels.
"""

from __future__ import annotations

import asyncio
import logging

from revalidation.application.ports.revalidator_port import (
    RevalidatorPort,
    RevalidatorUnavailableError,
)
from revalidation.entities.validation_result import ValidationResult

logger = logging.getLogger("semantic_gateway.revalidation.cross_encoder")


def predict_raw_scores(model, pairs, identity=None):
    """Return raw (pre-activation) scores from a sentence-transformers CrossEncoder.

    Some cross-encoders return raw logits, others apply a sigmoid by default. Asking for the
    identity activation gives the same raw scale for every model, so the sigmoid applied
    afterwards is always applied exactly once. The keyword was renamed between
    sentence-transformers versions (activation_fct -> activation_fn), hence the fallbacks.
    """
    if identity is None:
        try:
            from torch import nn  # imported lazily: torch is heavy

            identity = nn.Identity()
        except ImportError:
            identity = None
    if identity is not None:
        for kwarg in ("activation_fn", "activation_fct"):
            try:
                return model.predict(pairs, **{kwarg: identity})
            except TypeError:
                continue
    return model.predict(pairs)


class CrossEncoderRevalidatorAdapter(RevalidatorPort):
    """Implémentation cross-encoder du port RevalidatorPort."""

    def __init__(
        self,
        model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        timeout_seconds: float = 3.0,
        model=None,  # injectable pour les tests
    ) -> None:
        self._model_name = model_name
        self._timeout_seconds = timeout_seconds
        self._model = model

    def _get_model(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import CrossEncoder  # import local, dépendance lourde
        except ImportError as exc:  # pragma: no cover
            raise RevalidatorUnavailableError("sentence-transformers is not installed") from exc
        self._model = CrossEncoder(self._model_name)
        return self._model

    async def warmup(self) -> None:
        """Charge le modèle au démarrage plutôt qu'à la première requête."""
        await asyncio.to_thread(self._get_model)

    async def validate(
        self, question_text: str, candidate_question_text: str, min_confidence: float = 0.7
    ) -> ValidationResult:
        try:
            model = self._get_model()

            def _predict():
                score = predict_raw_scores(model, [(question_text, candidate_question_text)])
                return float(score[0])

            raw_score = await asyncio.wait_for(
                asyncio.to_thread(_predict), timeout=self._timeout_seconds
            )
        except Exception as exc:  # noqa: BLE001
            raise RevalidatorUnavailableError(str(exc)) from exc

        # Le score brut d'un cross-encoder MS-MARCO n'est pas borné [0,1] ;
        # on le normalise par une sigmoïde pour obtenir une confiance lisible.
        import math

        confidence = 1 / (1 + math.exp(-raw_score))
        is_valid = confidence >= min_confidence

        return ValidationResult(
            is_valid=is_valid,
            confidence=confidence,
            reason="cross_encoder_confirmed" if is_valid else "cross_encoder_rejected",
        )
