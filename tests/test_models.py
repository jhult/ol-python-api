import pytest

from olcs.models import (
    Author,
    Book,
    BookAuthor,
    BookSubject,
    BookVersion,
    Subject,
    Submission,
    Tenant,
)


@pytest.mark.asyncio
class TestTenantModel:
    async def test_create_tenant(self, db):
        tenant = Tenant(name="Springfield Library", slug="springfield")
        db.add(tenant)
        await db.commit()
        await db.refresh(tenant)
        assert tenant.id
        assert tenant.name == "Springfield Library"
        assert tenant.slug == "springfield"
        assert tenant.created_at
        assert tenant.updated_at

    async def test_slug_is_unique(self, db):
        t1 = Tenant(name="First", slug="unique-slug")
        t2 = Tenant(name="Second", slug="unique-slug")
        db.add(t1)
        await db.commit()
        db.add(t2)
        with pytest.raises(Exception):  # noqa: B017
            await db.commit()

    async def test_tenant_has_no_tenant_id(self, db):
        tenant = Tenant(name="Test", slug="test")
        assert not hasattr(tenant, "tenant_id") or tenant.tenant_id is None


@pytest.mark.asyncio
class TestBookModel:
    async def test_create_book(self, db):
        tenant = Tenant(name="Library", slug="lib")
        db.add(tenant)
        await db.commit()
        book = Book(
            title="The Great Gatsby", ol_work_id="OL18295W", tenant_id=tenant.id
        )
        db.add(book)
        await db.commit()
        await db.refresh(book)
        assert book.id
        assert book.title == "The Great Gatsby"
        assert book.tenant_id == tenant.id

    async def test_book_version(self, db):
        tenant = Tenant(name="Library", slug="lib2")
        db.add(tenant)
        await db.commit()
        book = Book(title="1984", tenant_id=tenant.id)
        db.add(book)
        await db.commit()
        version = BookVersion(
            book_id=book.id,
            tenant_id=tenant.id,
            title="1984",
            publisher="Secker & Warburg",
            publish_year=1949,
            raw_data={"key": "/works/OL1168091W"},
        )
        db.add(version)
        await db.commit()
        await db.refresh(version)
        assert version.id
        assert version.book_id == book.id
        assert version.raw_data == {"key": "/works/OL1168091W"}


@pytest.mark.asyncio
class TestAuthorModel:
    async def test_create_author(self, db):
        tenant = Tenant(name="Library", slug="lib3")
        db.add(tenant)
        await db.commit()
        author = Author(
            name="George Orwell", ol_author_id="OL37001A", tenant_id=tenant.id
        )
        db.add(author)
        await db.commit()
        await db.refresh(author)
        assert author.id
        assert author.name == "George Orwell"
        assert author.tenant_id == tenant.id

    async def test_book_author_join(self, db):
        tenant = Tenant(name="Library", slug="lib4")
        db.add(tenant)
        await db.commit()
        book = Book(title="1984", tenant_id=tenant.id)
        author = Author(name="George Orwell", tenant_id=tenant.id)
        db.add_all([book, author])
        await db.commit()
        ba = BookAuthor(book_id=book.id, author_id=author.id, tenant_id=tenant.id)
        db.add(ba)
        await db.commit()
        await db.refresh(ba)
        assert ba.id
        assert ba.tenant_id == tenant.id


@pytest.mark.asyncio
class TestSubjectModel:
    async def test_create_subject(self, db):
        tenant = Tenant(name="Library", slug="lib5")
        db.add(tenant)
        await db.commit()
        subject = Subject(name="Science Fiction", tenant_id=tenant.id)
        db.add(subject)
        await db.commit()
        await db.refresh(subject)
        assert subject.id
        assert subject.name == "Science Fiction"

    async def test_book_subject_join(self, db):
        tenant = Tenant(name="Library", slug="lib6")
        db.add(tenant)
        await db.commit()
        book = Book(title="Dune", tenant_id=tenant.id)
        subject = Subject(name="Science Fiction", tenant_id=tenant.id)
        db.add_all([book, subject])
        await db.commit()
        bs = BookSubject(book_id=book.id, subject_id=subject.id, tenant_id=tenant.id)
        db.add(bs)
        await db.commit()
        await db.refresh(bs)
        assert bs.id
        assert bs.tenant_id == tenant.id


@pytest.mark.asyncio
class TestSubmissionModel:
    async def test_create_submission(self, db):
        tenant = Tenant(name="Library", slug="lib7")
        db.add(tenant)
        await db.commit()
        sub = Submission(
            email_hmac="abc123hash",
            name_hash="def456hash",
            email_masked="u***@example.com",
            status="pending",
            tenant_id=tenant.id,
        )
        db.add(sub)
        await db.commit()
        await db.refresh(sub)
        assert sub.id
        assert sub.status == "pending"
        assert sub.email_hmac == "abc123hash"
        assert sub.name_hash == "def456hash"
        assert sub.email_masked == "u***@example.com"
        assert sub.tenant_id == tenant.id
