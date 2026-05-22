"""ClauseGuard AI — FastAPI application factory with lifespan management."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import setup_middleware

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: startup and shutdown hooks."""
    logger.info("Starting %s v%s", settings.APP_NAME, settings.APP_VERSION)

    # Warm up Redis connection
    try:
        from app.utils.redis_client import get_redis
        redis = get_redis()
        await redis.ping()
        logger.info("Redis connection established")
    except Exception as exc:
        logger.warning("Redis not available at startup: %s", exc)

    yield

    # Cleanup on shutdown
    logger.info("Shutting down %s", settings.APP_NAME)
    try:
        from app.utils.redis_client import close_redis
        await close_redis()
    except Exception as exc:
        logger.warning("Error closing Redis: %s", exc)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns:
        Configured FastAPI instance.
    """
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Multi-Jurisdictional Contract Compliance Analyzer. "
            "Analyse contracts for GDPR, SOX, CCPA, HIPAA, DORA compliance "
            "using Azure Document Intelligence OCR, GPT-4.1 Mini, and Pinecone RAG."
        ),
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
        openapi_url="/openapi.json" if settings.DEBUG else None,
        lifespan=lifespan,
    )

    # Register middleware (order matters — CORS first)
    setup_middleware(app)

    # Register exception handlers
    register_exception_handlers(app)

    # Mount API router
    from app.api.v1.router import api_router
    app.include_router(api_router)

    # ── Health checks ──────────────────────────────────────────────────────
    # /health            — back-compat catch-all (200 if process is alive)
    # /health/live       — Kubernetes liveness probe (process responsive)
    # /health/ready      — Kubernetes readiness probe (deps reachable)
    @app.get("/health", tags=["Health"])
    async def health() -> dict:
        """Return service health status (back-compat alias for /health/live)."""
        return {
            "status": "healthy",
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
        }

    @app.get("/health/live", tags=["Health"])
    async def health_live() -> dict:
        """Liveness probe — does NOT check dependencies. Returns 200 if process is up."""
        return {"status": "alive", "version": settings.APP_VERSION}

    @app.get("/health/ready", tags=["Health"])
    async def health_ready() -> dict:
        """Readiness probe — checks Redis (and, where available, DB) reachability."""
        deps: dict[str, str] = {}
        ok = True

        # Redis
        try:
            from app.utils.redis_client import get_redis
            redis = get_redis()
            await redis.ping()
            deps["redis"] = "ok"
        except Exception as exc:  # noqa: BLE001
            deps["redis"] = f"error: {exc.__class__.__name__}"
            ok = False

        # Database (best-effort — don't block readiness on async session import quirks)
        try:
            from sqlalchemy import text
            from app.database import async_session_factory
            async with async_session_factory() as db:
                await db.execute(text("SELECT 1"))
            deps["database"] = "ok"
        except Exception as exc:  # noqa: BLE001
            deps["database"] = f"error: {exc.__class__.__name__}"
            ok = False

        from fastapi import Response, status as http_status
        return Response(  # type: ignore[return-value]
            content=__import__("json").dumps(
                {"status": "ready" if ok else "degraded", "dependencies": deps}
            ),
            media_type="application/json",
            status_code=http_status.HTTP_200_OK if ok else http_status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    # API status page (human-readable, no CDN)
    from fastapi.responses import HTMLResponse  # noqa: F401 (needed for response_class)

    @app.get("/api-status", include_in_schema=False, response_class=HTMLResponse)
    async def api_status_page():
        html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>ClauseGuard AI — API Status</title>
<style>
  body{font-family:system-ui,sans-serif;background:#f8fafc;margin:0;padding:40px}
  .card{background:#fff;border-radius:12px;padding:32px;max-width:700px;margin:0 auto;box-shadow:0 1px 3px rgba(0,0,0,.1)}
  h1{color:#1e293b;margin:0 0 4px}
  .badge{display:inline-block;background:#dcfce7;color:#166534;border-radius:999px;padding:2px 12px;font-size:13px;font-weight:600}
  .route{padding:8px 0;border-bottom:1px solid #f1f5f9;display:flex;justify-content:space-between}
  .method{font-size:11px;font-weight:700;padding:2px 8px;border-radius:4px;color:#fff}
  .GET{background:#3b82f6}.POST{background:#10b981}.PUT{background:#f59e0b}.DELETE{background:#ef4444}.PATCH{background:#8b5cf6}
  .path{font-family:monospace;color:#334155;font-size:14px}
  .desc{font-size:12px;color:#64748b}
  h2{color:#475569;font-size:15px;margin:24px 0 8px}
</style>
</head>
<body>
<div class="card">
  <h1>ClauseGuard AI</h1>
  <p style="color:#64748b;margin:4px 0 16px">Multi-Jurisdictional Contract Compliance Platform</p>
  <span class="badge">&#x2713; API Healthy</span>
  <h2>Core Endpoints</h2>
  <div class="route"><span><span class="method POST">POST</span> <span class="path">/api/v1/auth/login</span></span><span class="desc">Authenticate &amp; obtain JWT</span></div>
  <div class="route"><span><span class="method POST">POST</span> <span class="path">/api/v1/contracts/upload</span></span><span class="desc">Upload contract PDF for OCR</span></div>
  <div class="route"><span><span class="method POST">POST</span> <span class="path">/api/v1/contracts/{id}/analyze</span></span><span class="desc">Start compliance analysis</span></div>
  <div class="route"><span><span class="method GET">GET</span> <span class="path">/api/v1/contracts/{id}/analysis/{run}/gaps</span></span><span class="desc">Retrieve compliance gaps</span></div>
  <div class="route"><span><span class="method POST">POST</span> <span class="path">/api/v1/contracts/{id}/query</span></span><span class="desc">RAG voice/text query</span></div>
  <div class="route"><span><span class="method GET">GET</span> <span class="path">/api/v1/analytics/portfolio</span></span><span class="desc">Portfolio risk analytics</span></div>
  <div class="route"><span><span class="method GET">GET</span> <span class="path">/api/v1/jurisdictions</span></span><span class="desc">List compliance jurisdictions</span></div>
  <div class="route"><span><span class="method GET">GET</span> <span class="path">/api/v1/billing/usage</span></span><span class="desc">Usage &amp; subscription status</span></div>
  <p style="margin-top:24px;font-size:12px;color:#94a3b8">Full OpenAPI schema: <code>/openapi.json</code> &nbsp;|&nbsp; Interactive docs: <code>/docs</code></p>
</div>
</body>
</html>"""
        return HTMLResponse(content=html)

    return app


app = create_app()
