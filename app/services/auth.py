from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Request
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import GatewayError
from app.core.logging import TENANT_ID_CTX
from app.db.models import APIKey, Tenant

_hasher = PasswordHasher()


@dataclass(slots=True)
class AuthContext:
    tenant_id: str
    api_key_id: str
    api_key_label: str


def hash_api_key(raw_key: str) -> str:
    return _hasher.hash(raw_key)


def verify_api_key(raw_key: str, key_hash: str) -> bool:
    try:
        return _hasher.verify(key_hash, raw_key)
    except VerifyMismatchError:
        return False


def generate_api_key() -> tuple[str, str]:
    prefix = secrets.token_hex(4)
    secret = secrets.token_urlsafe(24)
    raw_key = f"lpg_{prefix}.{secret}"
    return prefix, raw_key


def _extract_raw_key(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()

    x_api_key = request.headers.get("X-API-Key")
    if x_api_key:
        return x_api_key.strip()
    return None


def _extract_prefix(raw_key: str) -> str:
    # Key format: lpg_<prefix>.<secret>
    if "." not in raw_key:
        raise GatewayError(status_code=401, code="unauthorized", message="Invalid API key format")
    left = raw_key.split(".", 1)[0]
    if "_" not in left:
        raise GatewayError(status_code=401, code="unauthorized", message="Invalid API key format")
    return left.split("_", 1)[1]


async def authenticate_request(request: Request, session: AsyncSession) -> AuthContext:
    raw_key = _extract_raw_key(request)
    if not raw_key:
        raise GatewayError(status_code=401, code="unauthorized", message="Missing API key")

    prefix = _extract_prefix(raw_key)
    stmt: Select[tuple[APIKey, Tenant]] = (
        select(APIKey, Tenant)
        .join(Tenant, Tenant.id == APIKey.tenant_id)
        .where(APIKey.key_prefix == prefix)
        .limit(1)
    )
    result = await session.execute(stmt)
    row = result.first()
    if row is None:
        raise GatewayError(status_code=401, code="unauthorized", message="Invalid API key")

    api_key, tenant = row
    if api_key.revoked_at is not None or tenant.status != "active":
        raise GatewayError(status_code=401, code="unauthorized", message="Invalid API key")

    if not verify_api_key(raw_key, api_key.key_hash):
        raise GatewayError(status_code=401, code="unauthorized", message="Invalid API key")

    TENANT_ID_CTX.set(tenant.id)
    return AuthContext(tenant_id=tenant.id, api_key_id=api_key.id, api_key_label=api_key.label)


def mark_key_revoked(api_key: APIKey) -> None:
    api_key.revoked_at = datetime.utcnow()
