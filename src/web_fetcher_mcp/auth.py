from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from .config import settings


class APIKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Health check is exempt
        if request.url.path == "/health":
            return await call_next(request)

        if not settings.api_key:
            # No key configured — allow all (dev mode)
            return await call_next(request)

        key = request.headers.get("X-API-Key", "")
        if key != settings.api_key:
            return JSONResponse(
                status_code=401,
                content={"error": "Invalid or missing API key"},
            )

        return await call_next(request)
