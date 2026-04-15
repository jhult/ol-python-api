from datetime import UTC, datetime

from pydantic import BaseModel, Field


class BookCreate(BaseModel):
    title: str = Field(max_length=500)
    ol_work_id: str | None = Field(default=None, max_length=50)


class BookRead(BaseModel):
    id: str
    tenant_id: str
    title: str
    ol_work_id: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BookListRead(BaseModel):
    items: list[BookRead]
    total: int
    offset: int
    limit: int


class BookDetailRead(BaseModel):
    id: str
    tenant_id: str
    title: str
    ol_work_id: str | None
    versions: list["BookVersionRead"]
    authors: list["AuthorBriefRead"]
    subjects: list["SubjectBriefRead"]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AuthorBriefRead(BaseModel):
    id: str
    name: str
    ol_author_id: str | None

    model_config = {"from_attributes": True}


class SubjectBriefRead(BaseModel):
    id: str
    name: str

    model_config = {"from_attributes": True}


class BookVersionCreate(BaseModel):
    book_id: str
    title: str = Field(max_length=500)
    subtitle: str | None = Field(default=None, max_length=500)
    description: str | None = None
    publisher: str | None = Field(default=None, max_length=255)
    publish_year: int | None = None
    isbn_10: str | None = Field(default=None, max_length=20)
    isbn_13: str | None = Field(default=None, max_length=20)
    cover_url: str | None = Field(default=None, max_length=500)
    raw_data: dict | None = None


class BookVersionRead(BaseModel):
    id: str
    tenant_id: str
    book_id: str
    title: str
    subtitle: str | None
    description: str | None
    publisher: str | None
    publish_year: int | None
    isbn_10: str | None
    isbn_13: str | None
    cover_url: str | None
    raw_data: dict | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class VersionDiffRead(BaseModel):
    field: str
    from_value: str | None
    to_value: str | None


class VersionDiffResponse(BaseModel):
    version_1: BookVersionRead
    version_2: BookVersionRead
    diffs: list[VersionDiffRead]