from olcs.huey_config import huey


@huey.task()
def enqueue_ingestion(job_id: str, tenant_id: str, query: str | None, open_library_keys: list[str] | None):
    """Background task to ingest books from Open Library.

    This runs in the huey consumer process (sync). The actual fetching
    logic will be implemented when the Open Library client is built out.
    For now, this marks the job as running and then completed.
    """
    import sqlite3

    from olcs.config import settings

    conn = sqlite3.connect(settings.database_url.replace("sqlite+aiosqlite:///", ""))
    cursor = conn.cursor()

    cursor.execute("UPDATE ingestion_jobs SET status = 'running' WHERE id = ?", (job_id,))
    conn.commit()

    # TODO: implement Open Library fetching logic
    # 1. If query, search OL API and fetch matching works
    # 2. If open_library_keys, fetch each work directly
    # 3. Create/update Book, BookVersion, Author records
    # 4. Log activity to IngestionLog
    # 5. Update job status to completed or failed

    cursor.execute("UPDATE ingestion_jobs SET status = 'completed' WHERE id = ?", (job_id,))
    conn.commit()
    conn.close()