from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.services.auth import AuthContext, authenticate_request
from app.services.gateway import GatewayService


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async for session in get_db_session():
        yield session


def get_redis_client(request: Request) -> Any:
    redis: Any = request.app.state.redis
    return redis


def get_gateway_service(request: Request) -> GatewayService:
    service: GatewayService = request.app.state.gateway_service
    return service


async def get_auth_context(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthContext:
    auth = await authenticate_request(request, db)
    request.state.tenant_id = auth.tenant_id
    return auth
