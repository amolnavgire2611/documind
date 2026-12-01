# Author: Amol Navgire
from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from redis import Redis
from redis.exceptions import RedisError

from app.api.routes import activity, ai_tools, auth, conversations, documents, intelligence, notifications, organizations, retention, search, usage
from app.core.config import get_settings
from app.security.headers import add_security_headers
from app.middleware.correlation import CorrelationIDMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.logging import get_logger
from app.db.session import get_db, Session

settings = get_settings()
logger = get_logger("documind")

app = FastAPI(title="DocuMind AI", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")

# Correlation ID middleware (must be early)
app.add_middleware(CorrelationIDMiddleware)

# Rate limiting middleware
app.add_middleware(RateLimitMiddleware)

# CORS with restricted origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-CSRF-Token"],
    expose_headers=["X-Request-ID", "X-Total-Count", "X-Page", "X-Page-Size"],
)

# Security headers middleware
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
    return response

# Include routers
app.include_router(auth.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(search.router, prefix="/api/v1")
app.include_router(ai_tools.router, prefix="/api/v1")
app.include_router(conversations.router, prefix="/api/v1")
app.include_router(usage.router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(activity.router, prefix="/api/v1")
app.include_router(organizations.router, prefix="/api/v1")
app.include_router(retention.router, prefix="/api/v1")
app.include_router(intelligence.router, prefix="/api/v1")

# Global exception handler
@app.exception_handler(Exception)
async def safe_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception", exc_info=exc)
    if request.url.path.startswith("/api/"):
        return JSONResponse(status_code=500, content={"detail": "An unexpected server error occurred"})
    raise exc

# Health endpoint
@app.get("/api/v1/health", tags=["health"])
def health():
    return {
        "status": "ok",
        "service": "documind-ai",
        "environment": settings.app_env,
        "embedding_provider": settings.embedding_provider,
        "llm_provider": settings.llm_provider,
    }


@app.get("/api/v1/health/db", tags=["health"])
def health_db(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "service": "database"}
    except Exception as exc:
        logger.error("Database health check failed", exc_info=exc)
        return JSONResponse(status_code=503, content={"status": "error", "service": "database"})


@app.get("/api/v1/health/ready", tags=["health"])
def health_ready(db: Session = Depends(get_db)):
    """Readiness probe: checks required database and Redis connectivity."""
    try:
        db.execute(text("SELECT 1"))
        with Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1) as redis:
            redis.ping()
        return {"status": "ready", "service": "documind-ai"}
    except Exception as exc:
        logger.error("Readiness check failed", exc_info=exc)
        return JSONResponse(status_code=503, content={"status": "not ready", "service": "documind-ai"})


@app.get("/api/v1/health/redis", tags=["health"])
def health_redis():
    try:
        with Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1) as redis:
            redis.ping()
        return {"status": "ok", "service": "redis"}
    except RedisError as exc:
        logger.error("Redis health check failed", exc_info=exc)
        return JSONResponse(status_code=503, content={"status": "error", "service": "redis"})


@app.get("/api/v1/health/live", tags=["health"])
def health_live():
    """Liveness probe that does not depend on external services."""
    return {"status": "alive", "service": "documind-ai"}
