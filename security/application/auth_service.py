"""Service applicatif d'authentification par clé API et résolution du tenant."""
from __future__ import annotations

import hashlib
import hmac
import logging

from security.entities.tenant import Tenant

logger = logging.getLogger("semantic_gateway.security.auth")


class InvalidAPIKeyError(Exception):
    """Levée quand la clé API fournie est absente, invalide, ou le tenant inactif."""


def hash_api_key(raw_key: str) -> str:
    """Hash SHA-256 de la clé API. On ne stocke/compare jamais la clé en clair."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


class AuthService:
    """Résout un tenant à partir d'une clé API brute, sans jamais logger la clé
    elle-même (uniquement son hash tronqué, pour le traçage sans fuite de secret).
    """

    def __init__(self, tenants_by_key_hash: dict[str, Tenant]) -> None:
        self._tenants_by_key_hash = tenants_by_key_hash

    def authenticate(self, raw_api_key: str | None) -> Tenant:
        if not raw_api_key or not raw_api_key.strip():
            raise InvalidAPIKeyError("Missing API key")

        key_hash = hash_api_key(raw_api_key.strip())
        tenant = self._tenants_by_key_hash.get(key_hash)

        if tenant is None:
            logger.warning("Auth failed: unknown key (hash prefix=%s)", key_hash[:8])
            raise InvalidAPIKeyError("Invalid API key")

        if not tenant.is_active:
            logger.warning("Auth failed: tenant %s is inactive", tenant.id)
            raise InvalidAPIKeyError("Tenant is inactive")

        return tenant

    @staticmethod
    def constant_time_compare(a: str, b: str) -> bool:
        """Comparaison à temps constant pour éviter les attaques temporelles."""
        return hmac.compare_digest(a, b)
