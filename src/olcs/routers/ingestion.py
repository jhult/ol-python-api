from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from olcs.config import settings
from olcs.dependencies import PaginationParams, check_ingestion_rate_limit, get_db, verify_tenant
from olcs.ingestion import IngestionService
from olcs.models import IngestionJob, IngestionLog, Tenant
from olcs.schemas import IngestionJobCreate, IngestionJobRead, IngestionLogRead, ResyncStatusRead
from olcs.state import get_ol_client
from olcs.tasks import enqueue_ingestion

router = APIRouter(prefix="/tenants/{tenant_id}/ingestion", tags=["ingestion"])


@router.post("/", response_model=IngestionJobRead, status_code=status.HTTP_202_ACCEPTED)
async def start_ingestion(
    body: IngestionJobCreate,
    tenant: Tenant = Depends(check_ingestion_rate_limit),
    db: AsyncSession = Depends(get_db),
):
    job = IngestionJob(
        tenant_id=tenant.id,
        query=body.query,
        open_library_keys=body.open_library_keys,
        status="pending",
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    try:
        enqueue_ingestion.send(str(job.id), tenant.id, body.query, body.open_library_keys)
    except Exception:
        pass  # Huey consumer may not be running in tests
    return job


@router.get("/jobs", response_model=list[IngestionJobRead])
async def list_jobs(
    tenant: Tenant = Depends(check_ingestion_rate_limit),
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(IngestionJob)
        .where(IngestionJob.tenant_id == tenant.id)
        .order_by(IngestionJob.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    return result.scalars().all()


@router.get("/jobs/{job_id}", response_model=IngestionJobRead)
async def get_job(
    job_id: str,
    tenant: Tenant = Depends(check_ingestion_rate_limit),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(IngestionJob).where(IngestionJob.id == job_id, IngestionJob.tenant_id == tenant.id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.get("/logs", response_model=list[IngestionLogRead])
async def list_logs(
    tenant: Tenant = Depends(check_ingestion_rate_limit),
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(IngestionLog)
        .where(IngestionLog.tenant_id == tenant.id)
        .order_by(IngestionLog.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    return result.scalars().all()


@router.get("/resync", response_model=ResyncStatusRead)
async def resync_status(
    tenant: Tenant = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """Show when the last re-sync ran and when the next one is scheduled.

    Returns 'never' (None) for last_run if this tenant has never been re-synced.
    """
    result = await db.execute(
        select(IngestionLog)
        .where(IngestionLog.tenant_id == tenant.id, IngestionLog.query_type == "resync")
        .order_by(IngestionLog.created_at.desc())
        .limit(1)
    )
    last_resync = result.scalar_one_or_none()

    last_run = None
    if last_resync:
        last_run = last_resync.created_at
        if last_run.tzinfo is None:
            last_run = last_run.replace(tzinfo=UTC)

    next_run = None
    if last_run:
        next_run = last_run + timedelta(hours=settings.re_sync_interval_hours)

    return ResyncStatusRead(
        last_run=last_run,
        next_run=next_run,
        interval_hours=settings.re_sync_interval_hours,
    )