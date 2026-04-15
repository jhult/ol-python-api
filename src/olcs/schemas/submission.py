from datetime import UTC, datetime

from pydantic import BaseModel, EmailStr, Field


class BookIdentifier(BaseModel):
    open_library_key: str | None = Field(default=None, max_length=100)
    isbn: str | None = Field(default=None, max_length=20)


class SubmissionCreate(BaseModel):
    email: EmailStr
    name: str = Field(max_length=255)
    books: list[BookIdentifier] = Field(min_length=1, max_length=50)


class SubmissionBookRead(BaseModel):
    identifier_type: str
    identifier_value: str
    book_id: str | None
    resolved: bool

    model_config = {"from_attributes": True}


class SubmissionRead(BaseModel):
    id: str
    tenant_id: str
    email_masked: str
    name_hash: str
    status: str
    books: list[SubmissionBookRead]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}