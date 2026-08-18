"""Service applicatif de métriques : hit rate, latence, erreurs par type.

Stockage en mémoire simple ; l'exposition Prometheus est faite par
l'adapter infrastructure (prometheus_exporter.py) qui lit ces compteurs.
"""
from __future__ import annotations

import threading
from collections import defaultdict


class MetricsService:
    """Compteurs thread-safe en mémoire, exposés ensuite au format Prometheus."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._latencies_ms: list[float] = []

    def increment(self, name: str, value: int = 1) -> None:
        with self._lock:
            self._counters[name] += value

    def record_latency(self, latency_ms: float) -> None:
        with self._lock:
            self._latencies_ms.append(latency_ms)
            # on garde une fenêtre glissante pour éviter une croissance infinie
            if len(self._latencies_ms) > 10_000:
                self._latencies_ms = self._latencies_ms[-10_000:]

    def snapshot(self) -> dict:
        with self._lock:
            total = self._counters.get("cache_evaluations_total", 0)
            hits = self._counters.get("cache_hits_total", 0)
            hit_rate = (hits / total) if total > 0 else 0.0
            avg_latency = (
                sum(self._latencies_ms) / len(self._latencies_ms)
                if self._latencies_ms
                else 0.0
            )
            return {
                "counters": dict(self._counters),
                "hit_rate": round(hit_rate, 4),
                "avg_latency_ms": round(avg_latency, 2),
                "sample_count": len(self._latencies_ms),
            }
