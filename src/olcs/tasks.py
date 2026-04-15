"""Huey background tasks for Open Library ingestion.

Runs in a separate process (the huey consumer). Uses synchronous DB
operations since huey doesn't support async. The IngestionService
is called via asyncio.run() to reuse the async OL client and DB
operations.
"""

import asyncio
import logging

from huey import crontab

from olcs.config import settings
from olcs.huey_config import huey

logger = logging.getLogger(__name__)


@huey.task()
def enqueue_ingestion(
    job_id: str, tenant_id: str, query: str | None, open_library_keys: list[str] | None
):
    """Background task to ingest books from Open Library.

    Marks the job as running, then completed or failed.
    If OL is completely down, the job fails gracefully without
    crashing the app. Existing books remain searchable.
    """
    import sqlite3

    db_path = settings.database_url.replace("sqlite+aiosqlite:///", "")

    # Mark job as running
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "UPDATE ingestion_jobs SET status = 'running' WHERE id = ?", (job_id,)
        )
        conn.commit()

        try:
            asyncio.run(_run_ingestion(job_id, tenant_id, query, open_library_keys))
            conn.execute(
                "UPDATE ingestion_jobs SET status = 'completed' WHERE id = ?", (job_id,)
            )
        except Exception as e:
            logger.error("Ingestion job %s failed: %s", job_id, e)
            conn.execute(
                "UPDATE ingestion_jobs "
                "SET status = 'failed', error_message = ? WHERE id = ?",
                (str(e), job_id),
            )
        conn.commit()
    finally:
        conn.close()


@huey.periodic_task(crontab("0 */6 * * *"))
def scheduled_resync():
    """Periodically re-ingest all previously ingested queries across all tenants.

    Runs every 6 hours by default (configurable via RE_SYNC_INTERVAL_HOURS).
    Finds unique query_type/query_value pairs from past IngestionLog entries
    and re-runs them. Skips tenants with no ingestion history.
    """
    import sqlite3

    db_path = settings.database_url.replace("sqlite+aiosqlite:///", "")

    conn = sqlite3.connect(db_path)
    try:
        # Get all tenant IDs that have ingestion logs
        rows = conn.execute(
            "SELECT DISTINCT tenant_id FROM ingestion_logs WHERE query_type != 'resync'"
        ).fetchall()

        for (tenant_id,) in rows:
            # Get unique query_type/query_value pairs for this tenant
            pairs = conn.execute(
                "SELECT DISTINCT query_type, query_value FROM ingestion_logs "
                "WHERE tenant_id = ? AND query_type != 'resync' "
                "AND query_value IS NOT NULL",
                (tenant_id,),
            ).fetchall()

            if not pairs:
                continue

            for query_type, query_value in pairs:
                try:
                    if query_type == "author":
                        asyncio.run(_run_resync(tenant_id, "author", query_value))
                    elif query_type == "subject":
                        asyncio.run(_run_resync(tenant_id, "subject", query_value))
                except Exception as e:
                    logger.error(
                        "Re-sync failed for tenant %s, %s:%s: %s",
                        tenant_id,
                        query_type,
                        query_value,
                        e,
                    )
    finally:
        conn.close()


async def _run_resync(tenant_id: str, query_type: str, query_value: str):
    """Run a single re-ingestion using the async IngestionService."""
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    from olcs.db import Base
    from olcs.ingestion import IngestionService
    from olcs.open_library import OpenLibraryClient

    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    async with (
        OpenLibraryClient(min_interval=0.34) as client,
        async_session() as session,
    ):
        service = IngestionService(db=session, client=client)
        if query_type == "author":
            await service.ingest_by_author(tenant_id, query_value)
        elif query_type == "subject":
            await service.ingest_by_subject(tenant_id, query_value)

    await engine.dispose()


async def _run_ingestion(
    job_id: str, tenant_id: str, query: str | None, open_library_keys: list[str] | None
):
    """Run the actual ingestion using async code."""
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    from olcs.config import settings as app_settings
    from olcs.db import Base
    from olcs.ingestion import IngestionService
    from olcs.open_library import OpenLibraryClient

    engine = create_async_engine(app_settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    async with (
        OpenLibraryClient(min_interval=0.34) as client,
        async_session() as session,
    ):
        service = IngestionService(db=session, client=client)

        if query:
            if query.startswith("author:"):
                author_name = query[len("author:") :]
                await service.ingest_by_author(
                    tenant_id, author_name, job_id=job_id
                )
            elif query.startswith("subject:"):
                subject = query[len("subject:") :]
                await service.ingest_by_subject(tenant_id, subject, job_id=job_id)
            else:
                # Default: try as a general search, which creates books from results
                await service.ingest_by_author(tenant_id, query, job_id=job_id)

    await engine.dispose()
