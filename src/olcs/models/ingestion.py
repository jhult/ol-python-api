from sqlalchemy import JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from olcs.db import TenantModel


class IngestionJob(TenantModel):
    __tablename__ = "ingestion_jobs"

    query: Mapped[str | None] = mapped_column(String(500))
    open_library_keys: Mapped[list[str] | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    error_message: Mapped[str | None] = mapped_column(Text)


class IngestionLog(TenantModel):
    __tablename__ = "ingestion_logs"

    job_id: Mapped[str | None] = mapped_column(String(36), index=True)
    query_type: Mapped[str | None] = mapped_column(String(50))
    query_value: Mapped[str | None] = mapped_column(String(500))
    books_fetched: Mapped[int] = mapped_column(default=0)
    books_added: Mapped[int] = mapped_column(default=0)
    books_updated: Mapped[int] = mapped_column(default=0)
    books_unchanged: Mapped[int] = mapped_column(default=0)
    books_failed: Mapped[int] = mapped_column(default=0)
    error_messages: Mapped[list[str] | None] = mapped_column(JSON)
