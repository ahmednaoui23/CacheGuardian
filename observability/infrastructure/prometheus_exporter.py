"""Adapter infrastructure : expose les métriques au format texte Prometheus."""
from __future__ import annotations

from observability.application.metrics_service import MetricsService


def render_prometheus(metrics: MetricsService) -> str:
    """Génère le texte au format d'exposition Prometheus pour l'endpoint /metrics."""
    snapshot = metrics.snapshot()
    lines: list[str] = []

    lines.append("# HELP semantic_gateway_cache_hit_rate Cache hit rate (0-1)")
    lines.append("# TYPE semantic_gateway_cache_hit_rate gauge")
    lines.append(f"semantic_gateway_cache_hit_rate {snapshot['hit_rate']}")

    lines.append("# HELP semantic_gateway_avg_latency_ms Average request latency in ms")
    lines.append("# TYPE semantic_gateway_avg_latency_ms gauge")
    lines.append(f"semantic_gateway_avg_latency_ms {snapshot['avg_latency_ms']}")

    lines.append("# HELP semantic_gateway_events_total Counter of events by type")
    lines.append("# TYPE semantic_gateway_events_total counter")
    for name, value in snapshot["counters"].items():
        lines.append(f'semantic_gateway_events_total{{event="{name}"}} {value}')

    return "\n".join(lines) + "\n"
