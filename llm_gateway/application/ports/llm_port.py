"""Port abstrait : contrat pour tout fournisseur LLM."""

from __future__ import annotations

from abc import ABC, abstractmethod

from llm_gateway.entities.llm_response import LLMResponse


class LLMPort(ABC):
    @abstractmethod
    async def complete(self, prompt: str, model: str | None = None) -> LLMResponse:
        raise NotImplementedError


class LLMUnavailableError(Exception):
    """Levée si aucun fournisseur LLM (y compris fallback) n'a pu répondre."""
