import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from olcs.db import Base
from olcs.models import Author, Book, BookAuthor, BookSubject, BookVersion, Submission, Subject, Tenant


@pytest_asyncio.fixture
async def engine():
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session(engine):
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session


@pytest.mark.asyncio
class TestTenantModel:
    async def test_create_tenant(self, session):
        tenant = Tenant(name="Springfield Library", slug="springfield")
        session.add(tenant)
        await session.commit()
        await session.refresh(tenant)
        assert tenant.id
        assert tenant.name == "Springfield Library"
        assert tenant.slug == "springfield"
        assert tenant.created_at
        assert tenant.updated_at

    async def test_slug_is_unique(self, session):
        t1 = Tenant(name="First", slug="unique-slug")
        t2 = Tenant(name="Second", slug="unique-slug")
        session.add(t1)
        await session.commit()
        session.add(t2)
        with pytest.raises(Exception):
            await session.commit()

    async def test_tenant_has_no_tenant_id(self, session):
        tenant = Tenant(name="Test", slug="test")
        assert not hasattr(tenant, "tenant_id") or tenant.tenant_id is None


@pytest.mark.asyncio
class TestBookModel:
    async def test_create_book(self, session):
        tenant = Tenant(name="Library", slug="lib")
        session.add(tenant)
        await session.commit()
        book = Book(title="The Great Gatsby", ol_work_id="OL18295W", tenant_id=tenant.id)
        session.add(book)
        await session.commit()
        await session.refresh(book)
        assert book.id
        assert book.title == "The Great Gatsby"
        assert book.tenant_id == tenant.id

    async def test_book_version(self, session):
        tenant = Tenant(name="Library", slug="lib2")
        session.add(tenant)
        await session.commit()
        book = Book(title="1984", tenant_id=tenant.id)
        session.add(book)
        await session.commit()
        version = BookVersion(
            book_id=book.id,
            tenant_id=tenant.id,
            title="1984",
            publisher="Secker & Warburg",
            publish_year=1949,
            raw_data={"key": "/works/OL1168091W"},
        )
        session.add(version)
        await session.commit()
        await session.refresh(version)
        assert version.id
        assert version.book_id == book.id
        assert version.raw_data == {"key": "/works/OL1168091W"}


@pytest.mark.asyncio
class TestAuthorModel:
    async def test_create_author(self, session):
        tenant = Tenant(name="Library", slug="lib3")
        session.add(tenant)
        await session.commit()
        author = Author(name="George Orwell", ol_author_id="OL37001A", tenant_id=tenant.id)
        session.add(author)
        await session.commit()
        await session.refresh(author)
        assert author.id
        assert author.name == "George Orwell"
        assert author.tenant_id == tenant.id

    async def test_book_author_join(self, session):
        tenant = Tenant(name="Library", slug="lib4")
        session.add(tenant)
        await session.commit()
        book = Book(title="1984", tenant_id=tenant.id)
        author = Author(name="George Orwell", tenant_id=tenant.id)
        session.add_all([book, author])
        await session.commit()
        ba = BookAuthor(book_id=book.id, author_id=author.id, tenant_id=tenant.id)
        session.add(ba)
        await session.commit()
        await session.refresh(ba)
        assert ba.id
        assert ba.tenant_id == tenant.id


@pytest.mark.asyncio
class TestSubjectModel:
    async def test_create_subject(self, session):
        tenant = Tenant(name="Library", slug="lib5")
        session.add(tenant)
        await session.commit()
        subject = Subject(name="Science Fiction", tenant_id=tenant.id)
        session.add(subject)
        await session.commit()
        await session.refresh(subject)
        assert subject.id
        assert subject.name == "Science Fiction"

    async def test_book_subject_join(self, session):
        tenant = Tenant(name="Library", slug="lib6")
        session.add(tenant)
        await session.commit()
        book = Book(title="Dune", tenant_id=tenant.id)
        subject = Subject(name="Science Fiction", tenant_id=tenant.id)
        session.add_all([book, subject])
        await session.commit()
        bs = BookSubject(book_id=book.id, subject_id=subject.id, tenant_id=tenant.id)
        session.add(bs)
        await session.commit()
        await session.refresh(bs)
        assert bs.id
        assert bs.tenant_id == tenant.id


@pytest.mark.asyncio
class TestSubmissionModel:
    async def test_create_submission(self, session):
        tenant = Tenant(name="Library", slug="lib7")
        session.add(tenant)
        await session.commit()
        sub = Submission(
            email_hmac="abc123hash",
            name_hash="def456hash",
            status="pending",
            tenant_id=tenant.id,
        )
        session.add(sub)
        await session.commit()
        await session.refresh(sub)
        assert sub.id
        assert sub.status == "pending"
        assert sub.email_hmac == "abc123hash"
        assert sub.name_hash == "def456hash"
        assert sub.tenant_id == tenant.id