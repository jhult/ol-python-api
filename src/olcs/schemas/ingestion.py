from datetime import UTC, datetime

from pydantic import BaseModel, Field, model_validator


class IngestionJobCreate(BaseModel):
    query: str | None = Field(default=None, max_length=500)
    open_library_keys: list[str] | None = None

    @model_validator(mode="after")
    def check_at_least_one(self):
        if not self.query and not self.open_library_keys:
            raise ValueError("Provide at least one of query or open_library_keys")
        return self


class IngestionJobRead(BaseModel):
    id: str
    tenant_id: str
    query: str | None
    open_library_keys: list[str] | None
    status: str
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IngestionLogRead(BaseModel):
    id: str
    tenant_id: str
    job_id: str | None
    query_type: str | None
    query_value: str | None
    books_fetched: int
    books_added: int
    books_updated: int
    books_unchanged: int
    books_failed: int
    error_messages: list[str] | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ResyncStatusRead(BaseModel):
    last_run: datetime | None = None
    next_run: datetime | None = None
    interval_hours: int