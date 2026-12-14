"""Adapter concret : LiteLLM comme connecteur multi-fournisseur (OpenAI, Groq,
Anthropic, Azure, +100 autres). On ne réimplémente pas la plomberie de chaque
provider : LiteLLM la gère, notre valeur reste dans caching/revalidation.
"""

from __future__ import annotations

import asyncio
import logging
import time

from llm_gateway.application.ports.llm_port import LLMPort, LLMUnavailableError
from llm_gateway.entities.llm_response import LLMResponse

logger = logging.getLogger("semantic_gateway.llm_gateway.litellm")


class LiteLLMAdapter(LLMPort):
    """Implémentation LLMPort basée sur la librairie `litellm`."""

    def __init__(
        self,
        default_model: str = "groq/llama-3.3-70b-versatile",
        api_key: str | None = None,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        self._default_model = default_model
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries

    async def complete(self, prompt: str, model: str | None = None) -> LLMResponse:
        try:
            import litellm  # import local: dépendance optionnelle
        except ImportError as exc:  # pragma: no cover
            raise LLMUnavailableError("litellm package is not installed") from exc

        target_model = model or self._default_model
        last_exc: Exception | None = None

        for attempt in range(self._max_retries + 1):
            start = time.monotonic()
            try:
                response = await asyncio.wait_for(
                    litellm.acompletion(
                        model=target_model,
                        messages=[{"role": "user", "content": prompt}],
                        api_key=self._api_key,
                    ),
                    timeout=self._timeout_seconds,
                )
                latency_ms = (time.monotonic() - start) * 1000
                choice = response.choices[0]
                usage = getattr(response, "usage", None)
                return LLMResponse(
                    text=choice.message.content,
                    provider=target_model.split("/")[0] if "/" in target_model else "litellm",
                    model=target_model,
                    prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                    completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
                    latency_ms=latency_ms,
                )
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < self._max_retries:
                    backoff = 0.5 * (2**attempt)
                    logger.warning(
                        "LiteLLM call failed (attempt %d/%d): %s. Retrying in %.1fs",
                        attempt + 1,
                        self._max_retries + 1,
                        exc,
                        backoff,
                    )
                    await asyncio.sleep(backoff)

        raise LLMUnavailableError(str(last_exc)) from last_exc
