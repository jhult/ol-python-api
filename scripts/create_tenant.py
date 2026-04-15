"""Create a tenant from the command line.

Usage: python scripts/create_tenant.py "Tenant Name" "tenant-slug"
"""

import asyncio
import sys

from sqlalchemy import select

from olcs.db import async_session
from olcs.models import Tenant


async def main(name: str, slug: str) -> None:
    async with async_session() as session:
        existing = await session.execute(select(Tenant).where(Tenant.slug == slug))
        if existing.scalar_one_or_none():
            print(f"Tenant with slug '{slug}' already exists.")
            return
        tenant = Tenant(name=name, slug=slug)
        session.add(tenant)
        await session.commit()
        await session.refresh(tenant)
        print(f"Created tenant: {tenant.name} (slug={tenant.slug}, id={tenant.id})")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python scripts/create_tenant.py <name> <slug>")
        sys.exit(1)
    asyncio.run(main(sys.argv[1], sys.argv[2]))