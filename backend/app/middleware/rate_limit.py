# Author: Amol Navgire
"""Rate limiting middleware using in-memory store (Redis-backed in production)."""

from __future__ import annotations

import time
import ipaddress
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.logging import get_logger
from app.core.config import get_settings
from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = get_logger("rate_limit")

# In-memory store: {key: [(timestamp,)]}
_request_history: dict[str, list[float]] = defaultdict(list)

# Rate limits: (max_requests, window_seconds)
# Development-friendly limits (Redis unavailable → process-local fallback)
_RATE_LIMITS = {
    "/api/v1/auth/login": (30, 60),
    "/api/v1/auth/register": (15, 60),
    "/api/v1/documents": (120, 60),
    "/api/v1/conversations/{id}/messages": (60, 60),
    "/api/v1/conversations/{id}/stream": (60, 60),
    "default": (300, 60),
}


def _get_limit(path: str) -> tuple[int, int]:
    for pattern, limit in _RATE_LIMITS.items():
        if pattern == "default":
            continue
        if _matches_route(path, pattern):
            return limit
    return _RATE_LIMITS["default"]


def _matches_route(path: str, pattern: str) -> bool:
    path_segments = path.strip("/").split("/")
    pattern_segments = pattern.strip("/").split("/")
    return len(path_segments) == len(pattern_segments) and all(
        expected.startswith("{") and expected.endswith("}") or actual == expected
        for actual, expected in zip(path_segments, pattern_segments, strict=True)
    )


def _get_bucket(path: str) -> str:
    for pattern in _RATE_LIMITS:
        if pattern == "default":
            continue
        if _matches_route(path, pattern):
            return pattern
    return "default"


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.settings = get_settings()
        self.redis = Redis.from_url(
            self.settings.redis_url,
            socket_connect_timeout=1,
            socket_timeout=1,
            decode_responses=True,
        )
        self.redis_available = True
        self.redis_retry_at = 0.0

    async def dispatch(self, request: Request, call_next):
        if getattr(request.app.state, "testing", False):
            return await call_next(request)

        # Forwarded headers are user-controlled unless a trusted proxy has
        # overwritten them. Ignore them by default to prevent limiter bypass.
        client_ip = request.client.host if request.client else "unknown"
        if get_settings().trust_proxy_headers:
            forwarded = request.headers.get("X-Forwarded-For", "")
            if forwarded:
                candidate = forwarded.split(",")[-1].strip()
                try:
                    client_ip = str(ipaddress.ip_address(candidate))
                except ValueError:
                    logger.warning("Ignoring invalid forwarded client address")

        path = request.url.path
        max_requests, window = _get_limit(path)
        key = f"documind:rate:{client_ip}:{_get_bucket(path)}"
        limited = False
        if not self.redis_available and time.monotonic() >= self.redis_retry_at:
            self.redis_available = True
        if self.redis_available:
            try:
                count = await self.redis.incr(key)
                if count == 1:
                    await self.redis.expire(key, window)
                limited = count > max_requests
            except RedisError:
                self.redis_available = False
                self.redis_retry_at = time.monotonic() + 5
                logger.warning("Redis rate limiting is unavailable; using the process-local limiter")

        if not self.redis_available:
            now = time.time()
            _request_history[key] = [t for t in _request_history[key] if now - t < window]
            limited = len(_request_history[key]) >= max_requests
            if not limited:
                _request_history[key].append(now)

        if limited:
            return JSONResponse(
                status_code=429,
                content={"detail": f"Rate limit exceeded. Max {max_requests} requests per {window}s."},
                headers={"Retry-After": str(window)},
            )

        response = await call_next(request)
        return response
