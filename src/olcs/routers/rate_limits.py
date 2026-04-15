from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from olcs.config import settings
from olcs.dependencies import get_db, verify_tenant
from olcs.models import RateLimit, Tenant
from olcs.schemas import RateLimitRead

router = APIRouter(prefix="/tenants/{tenant_id}/rate-limits", tags=["rate-limits"])


@router.get("/", response_model=RateLimitRead)
async def get_rate_limits(
    tenant: Tenant = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(UTC)

    # API rate limit info
    api_result = await db.execute(
        select(RateLimit).where(
            RateLimit.tenant_id == tenant.id,
            RateLimit.limit_type == "api",
        )
    )
    api_limit = api_result.scalar_one_or_none()

    if api_limit:
        api_count = api_limit.request_count
        api_window_start = api_limit.window_start
        if api_window_start.tzinfo is None:
            api_window_start = api_window_start.replace(tzinfo=UTC)
        api_ends = api_window_start + timedelta(
            seconds=settings.api_rate_limit_window_seconds
        )
    else:
        api_count = 0
        api_window_start = now
        api_ends = now + timedelta(seconds=settings.api_rate_limit_window_seconds)

    # Ingestion rate limit info
    ingestion_result = await db.execute(
        select(RateLimit).where(
            RateLimit.tenant_id == tenant.id,
            RateLimit.limit_type == "ingestion",
        )
    )
    ingestion_limit = ingestion_result.scalar_one_or_none()

    if ingestion_limit:
        ingestion_count = ingestion_limit.request_count
        ingestion_window_start = ingestion_limit.window_start
        if ingestion_window_start.tzinfo is None:
            ingestion_window_start = ingestion_window_start.replace(tzinfo=UTC)
        ingestion_ends = ingestion_window_start + timedelta(
            seconds=settings.ingestion_rate_limit_window_seconds
        )
    else:
        ingestion_count = 0
        ingestion_window_start = now
        ingestion_ends = now + timedelta(
            seconds=settings.ingestion_rate_limit_window_seconds
        )

    return RateLimitRead(
        tenant_id=tenant.id,
        api=RateLimitRead.RateLimitEntry(
            request_count=api_count,
            limit=settings.api_rate_limit_requests,
            window_start=api_window_start,
            window_ends_at=api_ends,
        ),
        ingestion=RateLimitRead.RateLimitEntry(
            request_count=ingestion_count,
            limit=settings.ingestion_rate_limit_requests,
            window_start=ingestion_window_start,
            window_ends_at=ingestion_ends,
        ),
    )
