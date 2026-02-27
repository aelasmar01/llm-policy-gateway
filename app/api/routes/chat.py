from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_auth_context, get_db, get_gateway_service, get_redis_client
from app.schemas.chat import ChatCompletionRequest, ChatCompletionResponse
from app.services.auth import AuthContext
from app.services.gateway import GatewayService

router = APIRouter(prefix="/v1/chat", tags=["chat"])


@router.post("/completions", response_model=ChatCompletionResponse)
async def chat_completions(
    payload: ChatCompletionRequest,
    response: Response,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
    redis: Any = Depends(get_redis_client),
    gateway: GatewayService = Depends(get_gateway_service),
) -> ChatCompletionResponse:
    request_id = getattr(request.state, "request_id", "")
    result, meta = await gateway.handle_chat_completion(
        payload,
        tenant_id=auth.tenant_id,
        request_id=request_id,
        db_session=db,
        redis=redis,
    )

    for key, value in meta.rate_limit_headers.items():
        response.headers[key] = value

    response.headers["X-Cache"] = "HIT" if meta.cache_hit else "MISS"
    response.headers["X-Policy-Decision"] = meta.decision
    request.state.provider = meta.provider
    request.state.model = meta.model
    request.state.decision = meta.decision
    request.state.cost_usd = meta.cost_usd

    return result
