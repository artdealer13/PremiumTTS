"""API key authentication middleware."""

import os
import secrets

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Validate X-API-Key header for protected routes."""

    _PUBLIC_PATHS = {
        "/",
        "/health",
        "/docs",
        "/openapi.json",
        "/favicon.ico",
        "/manifest.webmanifest",
        "/sw.js",
    }

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Keep public docs/static assets available without API key.
        if (
            path in self._PUBLIC_PATHS
            or path.startswith("/docs/")
            or path.startswith("/static/")
            or path.startswith("/audio/")
        ):
            return await call_next(request)

        expected_api_key = os.getenv("PREMIUM_TTS_API_KEY", "")

        # Dev/local mode: if API key is not configured, do not block requests.
        if not expected_api_key:
            return await call_next(request)

        provided_api_key = request.headers.get("X-API-Key", "")

        if (
            not provided_api_key
            or not expected_api_key
            or not secrets.compare_digest(provided_api_key, expected_api_key)
        ):
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or missing API key"},
            )

        return await call_next(request)
