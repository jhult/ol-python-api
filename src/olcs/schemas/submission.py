from datetime import UTC, datetime

from pydantic import BaseModel, Field


class SubmissionCreate(BaseModel):
    email: str = Field(max_length=255)
    name: str = Field(max_length=255)


class SubmissionRead(BaseModel):
    id: str
    tenant_id: str
    email_hmac: str
    name_hash: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}