from datetime import UTC, datetime

from pydantic import BaseModel, Field


class TenantCreate(BaseModel):
    name: str = Field(max_length=255)
    slug: str = Field(max_length=100)


class TenantRead(BaseModel):
    id: str
    name: str
    slug: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}