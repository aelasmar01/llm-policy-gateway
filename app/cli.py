from __future__ import annotations

import argparse
import asyncio

from app.db.models import APIKey, Tenant
from app.db.session import get_session_maker
from app.services.auth import generate_api_key, hash_api_key


async def create_tenant_and_key(name: str, label: str) -> tuple[str, str]:
    session_maker = get_session_maker()
    async with session_maker() as session:
        tenant = Tenant(name=name, status="active")
        session.add(tenant)
        await session.flush()

        prefix, raw_key = generate_api_key()
        api_key = APIKey(
            tenant_id=tenant.id,
            key_prefix=prefix,
            key_hash=hash_api_key(raw_key),
            label=label,
        )
        session.add(api_key)
        await session.commit()

        return tenant.id, raw_key


def main() -> None:
    parser = argparse.ArgumentParser(description="Admin CLI for LLM policy gateway")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_parser = subparsers.add_parser("create-tenant", help="Create a tenant and API key")
    create_parser.add_argument("--name", required=True, help="Tenant name")
    create_parser.add_argument("--label", default="default", help="API key label")

    args = parser.parse_args()

    if args.command == "create-tenant":
        tenant_id, api_key = asyncio.run(create_tenant_and_key(name=args.name, label=args.label))
        print(f"tenant_id={tenant_id}")
        print(f"api_key={api_key}")


if __name__ == "__main__":
    main()
