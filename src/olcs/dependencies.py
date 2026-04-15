import re
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Path, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from olcs.config import settings
from olcs.db import async_session
from olcs.models import RateLimit, Tenant

SLUG_PATTERN = re.compile(r"^[a-z0-9-]+$")


async def get_db():
    async with async_session() as session:
        yield session


async def verify_tenant(
    tenant_id: str = Path(
        ..., description="Tenant slug (lowercase alphanumeric with hyphens)"
    ),
    db: AsyncSession = Depends(get_db),
) -> Tenant:
    if not SLUG_PATTERN.match(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Tenant ID must be lowercase alphanumeric with hyphens",
        )
    result = await db.execute(select(Tenant).where(Tenant.slug == tenant_id))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found"
        )
    return tenant


def _make_aware(dt: datetime) -> datetime:
    """Ensure a datetime is timezone-aware (assume UTC if naive)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


async def _check_rate_limit(
    tenant: Tenant,
    db: AsyncSession,
    limit_type: str,
    max_requests: int,
    window_seconds: int,
    response: Response,
) -> Tenant:
    """Generic fixed-window rate limit check.

    Returns the tenant if allowed, raises 429 with Retry-After if exceeded.
    """
    if settings.testing:
        return tenant

    result = await db.execute(
        select(RateLimit).where(
            RateLimit.tenant_id == tenant.id,
            RateLimit.limit_type == limit_type,
        )
    )
    rate_limit = result.scalar_one_or_none()
    now = datetime.now(UTC)

    if not rate_limit:
        rate_limit = RateLimit(
            tenant_id=tenant.id,
            limit_type=limit_type,
            request_count=1,
            window_start=now,
        )
        db.add(rate_limit)
        await db.commit()
        await db.refresh(rate_limit)
        return tenant

    window_start = _make_aware(rate_limit.window_start)
    if (now - window_start).total_seconds() >= window_seconds:
        # Window expired, reset
        rate_limit.request_count = 1
        rate_limit.window_start = now
    else:
        rate_limit.request_count += 1

    await db.commit()

    if rate_limit.request_count > max_requests:
        window_start = _make_aware(rate_limit.window_start)
        retry_after = int(window_seconds - (now - window_start).total_seconds())
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(max(retry_after, 1))},
        )

    return tenant


async def check_rate_limit(
    tenant: Tenant = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
    response: Response = None,
) -> Tenant:
    """Check API rate limit: 60 requests per minute."""
    return await _check_rate_limit(
        tenant,
        db,
        limit_type="api",
        max_requests=settings.api_rate_limit_requests,
        window_seconds=settings.api_rate_limit_window_seconds,
        response=response,
    )


async def check_ingestion_rate_limit(
    tenant: Tenant = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
    response: Response = None,
) -> Tenant:
    """Check ingestion rate limit: 10 requests per hour."""
    return await _check_rate_limit(
        tenant,
        db,
        limit_type="ingestion",
        max_requests=settings.ingestion_rate_limit_requests,
        window_seconds=settings.ingestion_rate_limit_window_seconds,
        response=response,
    )


class PaginationParams:
    def __init__(
        self,
        offset: int = Query(0, ge=0, description="Number of items to skip"),
        limit: int = Query(20, ge=1, le=100, description="Number of items to return"),
    ):
        self.offset = offset
        self.limit = limit
