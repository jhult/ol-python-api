from datetime import UTC, datetime

from pydantic import BaseModel, Field


class AuthorCreate(BaseModel):
    name: str = Field(max_length=500)
    ol_author_id: str | None = Field(default=None, max_length=50)


class AuthorRead(BaseModel):
    id: str
    tenant_id: str
    name: str
    ol_author_id: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}