"""Routeur LLM : sélectionne le fournisseur et applique un fallback en cascade
si le fournisseur principal échoue.
"""
from __future__ import annotations

import logging

from llm_gateway.application.ports.llm_port import LLMPort, LLMUnavailableError
from llm_gateway.entities.llm_response import LLMResponse

logger = logging.getLogger("semantic_gateway.llm_gateway")


class LLMRouter:
    """Le domaine ne connaît qu'une liste ordonnée de LLMPort (primaire + fallbacks).
    Aucune dépendance directe à un fournisseur concret.
    """

    def __init__(self, providers: list[LLMPort]) -> None:
        if not providers:
            raise ValueError("At least one LLM provider is required")
        self._providers = providers

    async def complete(self, prompt: str, model: str | None = None) -> LLMResponse:
        last_error: Exception | None = None
        for provider in self._providers:
            try:
                return await provider.complete(prompt, model)
            except Exception as exc:  # noqa: BLE001
                logger.warning("LLM provider %s failed, trying next: %s", provider, exc)
                last_error = exc
        raise LLMUnavailableError(
            f"All LLM providers failed. Last error: {last_error}"
        )
