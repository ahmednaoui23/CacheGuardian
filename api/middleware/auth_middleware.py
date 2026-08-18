"""Middleware : authentifie chaque requête entrante via la clé API (header X-API-Key)."""
from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from security.application.auth_service import AuthService, InvalidAPIKeyError

# Endpoints publics ne nécessitant pas d'authentification
_PUBLIC_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}


class AuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, auth_service: AuthService) -> None:
        super().__init__(app)
        self._auth_service = auth_service

    async def dispatch(self, request: Request, call_next):
        if request.url.path in _PUBLIC_PATHS:
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")
        try:
            tenant = self._auth_service.authenticate(api_key)
        except InvalidAPIKeyError as exc:
            trace_id = getattr(request.state, "trace_id", None)
            return JSONResponse(
                status_code=401,
                content={"error": str(exc), "trace_id": trace_id},
            )

        request.state.tenant = tenant
        return await call_next(request)
