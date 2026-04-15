from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from olcs.dependencies import get_db, verify_tenant
from olcs.models import RateLimit, Tenant
from olcs.config import settings
from olcs.schemas import RateLimitRead

router = APIRouter(prefix="/tenants/{tenant_id}/rate-limits", tags=["rate-limits"])


@router.get("/", response_model=RateLimitRead)
async def get_rate_limits(
    tenant: Tenant = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    from datetime import UTC, datetime, timedelta

    result = await db.execute(select(RateLimit).where(RateLimit.tenant_id == tenant.id))
    rate_limit = result.scalar_one_or_none()

    if not rate_limit:
        return RateLimitRead(
            tenant_id=tenant.id,
            request_count=0,
            limit=settings.rate_limit_requests,
            window_start=datetime.now(UTC),
            window_ends_at=datetime.now(UTC) + timedelta(seconds=settings.rate_limit_window_seconds),
        )

    return RateLimitRead(
        tenant_id=tenant.id,
        request_count=rate_limit.request_count,
        limit=settings.rate_limit_requests,
        window_start=rate_limit.window_start,
        window_ends_at=rate_limit.window_start + timedelta(seconds=settings.rate_limit_window_seconds),
    )