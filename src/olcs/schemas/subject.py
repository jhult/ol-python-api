from datetime import UTC, datetime

from pydantic import BaseModel, Field


class SubjectCreate(BaseModel):
    name: str = Field(max_length=500)


class SubjectRead(BaseModel):
    id: str
    tenant_id: str
    name: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}