from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from redis.asyncio import Redis
from sqlalchemy import text

from app.api.routes import chat_router, health_router
from app.core.errors import GatewayError
from app.core.logging import REQUEST_ID_CTX, TENANT_ID_CTX, configure_logging
from app.core.settings import Settings, get_settings
from app.core.tracing import configure_tracing
from app.db.session import get_engine, get_session_maker
from app.providers.factory import create_provider_adapter
from app.services.audit import AuditService, AuditSigner
from app.services.gateway import GatewayService
from app.services.langfuse import LangfuseService
from app.services.policy import PolicyEngine

logger = logging.getLogger(__name__)


def _error_payload(
    code: str, message: str, details: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
        }
    }


async def _build_readiness_checker(app: FastAPI, settings: Settings) -> Callable[[], Any]:
    async def checker() -> dict[str, bool]:
        db_ok = False
        redis_ok = False
        opa_ok = False

        try:
            session_maker = get_session_maker()
            async with session_maker() as session:
                await session.execute(text("SELECT 1"))
            db_ok = True
        except Exception:  # noqa: BLE001
            db_ok = False

        try:
            redis: Any = app.state.redis
            pong = await redis.ping()
            redis_ok = bool(pong)
        except Exception:  # noqa: BLE001
            redis_ok = False

        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(f"{settings.opa_url.rstrip('/')}/health")
            opa_ok = response.status_code < 500
        except Exception:  # noqa: BLE001
            opa_ok = False

        return {"db": db_ok, "redis": redis_ok, "opa": opa_ok}

    return checker


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    settings = get_settings()

    engine = get_engine()
    redis: Any
    if settings.redis_url.startswith("fakeredis://"):
        from fakeredis.aioredis import FakeRedis

        redis = FakeRedis(decode_responses=True)
    else:
        redis = Redis.from_url(settings.redis_url, decode_responses=True)
    provider = create_provider_adapter(settings)
    policy_engine = PolicyEngine(settings)
    audit_service = AuditService(AuditSigner(settings.audit_signing_secret))
    langfuse_service = LangfuseService(settings)

    app.state.settings = settings
    app.state.redis = redis
    app.state.gateway_service = GatewayService(
        settings=settings,
        provider=provider,
        policy_engine=policy_engine,
        audit_service=audit_service,
        langfuse=langfuse_service,
    )
    app.state.readiness_checker = await _build_readiness_checker(app, settings)

    configure_tracing(settings=settings, app=app, sqlalchemy_engine=engine.sync_engine)

    yield

    await redis.close()
    await policy_engine.client.aclose()
    maybe_client = getattr(provider, "client", None)
    if maybe_client is not None:
        await maybe_client.aclose()


app = FastAPI(title="LLM Policy Gateway", lifespan=lifespan)
app.include_router(health_router)
app.include_router(chat_router)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next: Any) -> Response:
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    REQUEST_ID_CTX.set(request_id)
    request.state.request_id = request_id

    start = time.perf_counter()
    status_code = 500
    response: Response | None = None

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        if response is not None:
            response.headers["X-Request-ID"] = request_id
        tenant_id = getattr(request.state, "tenant_id", "")
        TENANT_ID_CTX.set(tenant_id)

        logger.info(
            "request_summary",
            extra={
                "request_id": request_id,
                "tenant_id": tenant_id,
                "route": request.url.path,
                "provider": getattr(request.state, "provider", ""),
                "model": getattr(request.state, "model", ""),
                "decision": getattr(request.state, "decision", ""),
                "latency_ms": elapsed_ms,
                "cost_usd": getattr(request.state, "cost_usd", 0.0),
                "status_code": status_code,
            },
        )


@app.exception_handler(GatewayError)
async def handle_gateway_error(request: Request, exc: GatewayError) -> JSONResponse:
    if not getattr(request.state, "decision", None):
        request.state.decision = exc.code
    headers: dict[str, str] = {}
    if exc.details and "headers" in exc.details and isinstance(exc.details["headers"], dict):
        headers = {str(k): str(v) for k, v in exc.details["headers"].items()}
    return JSONResponse(status_code=exc.status_code, content=exc.to_response(), headers=headers)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content=_error_payload(
            code="invalid_request",
            message="Invalid request payload",
            details={"errors": exc.errors()},
        ),
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled_exception", extra={"error": str(exc)})
    return JSONResponse(
        status_code=500,
        content=_error_payload(code="internal_error", message="Unexpected server error"),
    )


def run() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run("app.main:app", host=settings.app_host, port=settings.app_port, reload=False)
