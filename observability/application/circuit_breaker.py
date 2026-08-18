"""Circuit breaker générique : évite de marteler une dépendance externe déjà
en échec, et permet un fallback rapide plutôt que d'attendre un timeout à
chaque requête une fois la dépendance identifiée comme down.
"""
from __future__ import annotations

import time
from enum import Enum


class CircuitState(str, Enum):
    CLOSED = "closed"        # fonctionnement normal
    OPEN = "open"             # dépendance en échec, on court-circuite
    HALF_OPEN = "half_open"   # on teste si la dépendance est revenue


class CircuitBreaker:
    """Circuit breaker simple, en mémoire, par dépendance (ex: un par backend
    Qdrant/Redis/LLM). Pas de dépendance externe, testable unitairement.
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout_seconds: float = 30.0,
        name: str = "circuit",
    ) -> None:
        self._failure_threshold = failure_threshold
        self._recovery_timeout_seconds = recovery_timeout_seconds
        self.name = name
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> CircuitState:
        if self._state == CircuitState.OPEN and self._opened_at is not None:
            if time.monotonic() - self._opened_at >= self._recovery_timeout_seconds:
                self._state = CircuitState.HALF_OPEN
        return self._state

    def allow_request(self) -> bool:
        return self.state != CircuitState.OPEN

    def record_success(self) -> None:
        self._failure_count = 0
        self._state = CircuitState.CLOSED
        self._opened_at = None

    def record_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self._failure_threshold:
            self._state = CircuitState.OPEN
            self._opened_at = time.monotonic()
