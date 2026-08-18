"""Configuration de logging structuré (JSON) avec traceId, pour être ingérable
par n'importe quel backend d'observabilité (ELK, Datadog, Grafana Loki...).
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone


class JSONFormatter(logging.Formatter):
    """Formatte chaque log en une ligne JSON, avec traceId si présent dans `extra`."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        trace_id = getattr(record, "trace_id", None)
        if trace_id:
            payload["traceId"] = trace_id
        tenant_id = getattr(record, "tenant_id", None)
        if tenant_id:
            payload["tenantId"] = tenant_id
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_structured_logging(level: int = logging.INFO) -> None:
    """À appeler une fois au démarrage de l'application (composition root)."""
    root = logging.getLogger("semantic_gateway")
    root.setLevel(level)
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    root.addHandler(handler)
    root.propagate = False


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"semantic_gateway.{name}")
