"""Middleware : capture toute exception non gérée pour ne jamais laisser
remonter une erreur brute au client, et toujours logger avec le traceId.
"""
from __future__ import annotations

import logging

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from security.application.input_validator import InputValidationError

logger = logging.getLogger("semantic_gateway.api")


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace_id = getattr(request.state, "trace_id", None)
        try:
            return await call_next(request)
        except InputValidationError as exc:
            logger.info("Input validation failed", extra={"trace_id": trace_id})
            return JSONResponse(
                status_code=422, content={"error": str(exc), "trace_id": trace_id}
            )
        except Exception as exc:  # noqa: BLE001 - dernier filet de sécurité
            logger.error(
                "Unhandled exception: %s", exc, exc_info=True, extra={"trace_id": trace_id}
            )
            return JSONResponse(
                status_code=500,
                content={"error": "internal_server_error", "trace_id": trace_id},
            )
