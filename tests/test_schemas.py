from datetime import UTC, datetime

import pytest

from olcs.schemas import (
    AuthorCreate,
    AuthorRead,
    BookCreate,
    BookRead,
    BookVersionCreate,
    BookVersionRead,
    SubmissionCreate,
    SubmissionRead,
    SubjectCreate,
    SubjectRead,
    TenantCreate,
    TenantRead,
)


class TestTenantSchemas:
    def test_tenant_create(self):
        data = TenantCreate(name="Springfield Library", slug="springfield")
        assert data.name == "Springfield Library"
        assert data.slug == "springfield"

    def test_tenant_create_max_length(self):
        with pytest.raises(Exception):
            TenantCreate(name="x" * 256, slug="test")

    def test_tenant_read_from_attributes(self):
        class FakeTenant:
            id = "abc-123"
            name = "Springfield Library"
            slug = "springfield"
            created_at = datetime.now(UTC)
            updated_at = datetime.now(UTC)

        result = TenantRead.model_validate(FakeTenant())
        assert result.id == "abc-123"
        assert result.slug == "springfield"


class TestBookSchemas:
    def test_book_create(self):
        data = BookCreate(title="The Great Gatsby", ol_work_id="OL18295W")
        assert data.title == "The Great Gatsby"

    def test_book_create_optional_work_id(self):
        data = BookCreate(title="1984")
        assert data.ol_work_id is None

    def test_book_read_from_attributes(self):
        class FakeBook:
            id = "book-1"
            tenant_id = "tenant-1"
            title = "1984"
            ol_work_id = None
            created_at = datetime.now(UTC)
            updated_at = datetime.now(UTC)

        result = BookRead.model_validate(FakeBook())
        assert result.title == "1984"

    def test_book_version_create(self):
        data = BookVersionCreate(
            book_id="book-1",
            title="1984",
            publisher="Secker & Warburg",
            publish_year=1949,
        )
        assert data.publish_year == 1949

    def test_book_version_read_from_attributes(self):
        class FakeVersion:
            id = "ver-1"
            tenant_id = "tenant-1"
            book_id = "book-1"
            title = "1984"
            subtitle = None
            description = None
            publisher = "Secker & Warburg"
            publish_year = 1949
            isbn_10 = None
            isbn_13 = None
            cover_url = None
            raw_data = None
            created_at = datetime.now(UTC)
            updated_at = datetime.now(UTC)

        result = BookVersionRead.model_validate(FakeVersion())
        assert result.title == "1984"


class TestAuthorSchemas:
    def test_author_create(self):
        data = AuthorCreate(name="George Orwell", ol_author_id="OL37001A")
        assert data.name == "George Orwell"

    def test_author_create_optional_id(self):
        data = AuthorCreate(name="Unknown Author")
        assert data.ol_author_id is None


class TestSubjectSchemas:
    def test_subject_create(self):
        data = SubjectCreate(name="Science Fiction")
        assert data.name == "Science Fiction"


class TestSubmissionSchemas:
    def test_submission_create_accepts_plain_email(self):
        data = SubmissionCreate(
            email="user@example.com",
            name="Jane Doe",
            books=[{"open_library_key": "/works/OL18295W"}],
        )
        assert data.email == "user@example.com"
        assert len(data.books) == 1

    def test_submission_read_has_masked_email(self):
        class FakeSubmission:
            id = "sub-1"
            tenant_id = "tenant-1"
            email_masked = "u***@example.com"
            name_hash = "sha256_hash_value"
            status = "pending"
            books = []
            created_at = datetime.now(UTC)
            updated_at = datetime.now(UTC)

        result = SubmissionRead.model_validate(FakeSubmission())
        assert result.status == "pending"
        assert result.email_masked == "u***@example.com"