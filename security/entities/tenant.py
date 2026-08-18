"""Entité métier : un tenant (client/équipe) isolé dans le système multi-tenant."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tenant:
    id: str
    api_key_hash: str
    name: str
    is_active: bool = True
    rate_limit_per_minute: int = 60
