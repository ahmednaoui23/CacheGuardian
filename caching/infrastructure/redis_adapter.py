"""Adapter concret : Redis comme backend de cache exact-match.

Toute erreur réseau/Redis est convertie en ExactStoreUnavailableError.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime

from caching.application.ports.exact_store_port import (
    ExactStorePort,
    ExactStoreUnavailableError,
)
from caching.entities.cached_answer import CachedAnswer
from caching.entities.question import CriticalEntities

logger = logging.getLogger("semantic_gateway.caching.redis")


def _key(normalized_question: str, tenant_id: str) -> str:
    return f"exact:{tenant_id}:{normalized_question}"


class RedisExactStoreAdapter(ExactStorePort):
    """Implémentation Redis du port ExactStorePort.

    Nécessite `redis` (async client) installé. Le client est injectable
    pour rester testable sans instance Redis réelle.
    """

    def __init__(
        self,
        url: str = "redis://localhost:6379/0",
        timeout_seconds: float = 2.0,
        max_retries: int = 2,
        client=None,
    ) -> None:
        self._url = url
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._client = client

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            import redis.asyncio as redis  # import local: dépendance optionnelle
        except ImportError as exc:  # pragma: no cover
            raise ExactStoreUnavailableError("redis package is not installed") from exc
        self._client = redis.from_url(
            self._url, socket_timeout=self._timeout_seconds, decode_responses=True
        )
        return self._client

    async def _with_retry(self, coro):
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                return await asyncio.wait_for(coro, timeout=self._timeout_seconds)
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < self._max_retries:
                    backoff = 0.2 * (2**attempt)
                    logger.warning(
                        "Redis call failed (attempt %d/%d): %s. Retrying in %.1fs",
                        attempt + 1,
                        self._max_retries + 1,
                        exc,
                        backoff,
                    )
                    await asyncio.sleep(backoff)
        raise ExactStoreUnavailableError(str(last_exc)) from last_exc

    async def get(self, normalized_question: str, tenant_id: str) -> CachedAnswer | None:
        client = self._get_client()
        raw = await self._with_retry(client.get(_key(normalized_question, tenant_id)))
        if raw is None:
            return None
        data = json.loads(raw)
        return CachedAnswer(
            id=data["id"],
            question_text=data["question_text"],
            answer_text=data["answer_text"],
            tenant_id=data["tenant_id"],
            critical_entities=CriticalEntities(
                dates=frozenset(data["entity_dates"]),
                amounts=frozenset(data["entity_amounts"]),
                periods=frozenset(data["entity_periods"]),
                identifiers=frozenset(data["entity_identifiers"]),
            ),
            created_at=datetime.fromisoformat(data["created_at"]),
            ttl_seconds=data["ttl_seconds"],
            llm_provider=data["llm_provider"],
            llm_model=data["llm_model"],
        )

    async def set(self, normalized_question: str, answer: CachedAnswer) -> None:
        client = self._get_client()
        payload = json.dumps(
            {
                "id": answer.id,
                "question_text": answer.question_text,
                "answer_text": answer.answer_text,
                "tenant_id": answer.tenant_id,
                "entity_dates": list(answer.critical_entities.dates),
                "entity_amounts": list(answer.critical_entities.amounts),
                "entity_periods": list(answer.critical_entities.periods),
                "entity_identifiers": list(answer.critical_entities.identifiers),
                "created_at": answer.created_at.isoformat(),
                "ttl_seconds": answer.ttl_seconds,
                "llm_provider": answer.llm_provider,
                "llm_model": answer.llm_model,
            }
        )
        key = _key(answer.question_text.strip().lower(), answer.tenant_id)
        await self._with_retry(client.set(key, payload, ex=answer.ttl_seconds))

    async def delete(self, answer_id: str, tenant_id: str) -> bool:
        client = self._get_client()
        # Le cache exact-match est indexé par texte normalisé, pas par id ;
        # on scanne les clés du tenant pour retrouver l'entrée à supprimer.
        pattern = f"exact:{tenant_id}:*"
        deleted = False

        async def _scan_and_delete():
            nonlocal deleted
            async for key in client.scan_iter(match=pattern):
                raw = await client.get(key)
                if raw and json.loads(raw).get("id") == answer_id:
                    await client.delete(key)
                    deleted = True

        await self._with_retry(_scan_and_delete())
        return deleted

    async def health_check(self) -> bool:
        try:
            client = self._get_client()
            await asyncio.wait_for(client.ping(), timeout=self._timeout_seconds)
            return True
        except Exception:  # noqa: BLE001
            return False
