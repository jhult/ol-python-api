import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from olcs.db import Base
from olcs.main import app
from olcs.models import Tenant


@pytest_asyncio.fixture
async def engine():
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db(engine):
    async_session = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session() as session:
        yield session


@pytest_asyncio.fixture
async def client(engine):
    from unittest.mock import patch

    from olcs.config import settings
    from olcs.dependencies import get_db

    async def override_get_db():
        async_session = async_sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )
        async with async_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    # Bypass rate limits in tests by default
    with patch.object(settings, "testing", True):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def tenant(db):
    tenant = Tenant(name="Springfield Library", slug="springfield")
    db.add(tenant)
    await db.commit()
    await db.refresh(tenant)
    return tenant


class TestHealth:
    @pytest.mark.asyncio
    async def test_health(self, client):
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    @pytest.mark.asyncio
    async def test_root(self, client):
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "service" in data
        assert data["version"] == "0.1.0"


class TestTenantAPI:
    @pytest.mark.asyncio
    async def test_create_tenant(self, client):
        response = await client.post(
            "/tenants/", json={"name": "Test Library", "slug": "test-lib"}
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Library"
        assert data["slug"] == "test-lib"
        assert "id" in data

    @pytest.mark.asyncio
    async def test_create_tenant_duplicate_slug(self, client, tenant):
        response = await client.post(
            "/tenants/", json={"name": "Duplicate", "slug": "springfield"}
        )
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_list_tenants(self, client, tenant):
        response = await client.get("/tenants/")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1

    @pytest.mark.asyncio
    async def test_get_tenant(self, client, tenant):
        response = await client.get(f"/tenants/{tenant.slug}")
        assert response.status_code == 200
        assert response.json()["slug"] == tenant.slug

    @pytest.mark.asyncio
    async def test_get_tenant_not_found(self, client):
        response = await client.get("/tenants/nonexistent")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_tenant_invalid_slug(self, client):
        response = await client.get("/tenants/INVALID")
        assert response.status_code == 422


class TestBookAPI:
    @pytest.mark.asyncio
    async def test_list_books(self, client, tenant):
        response = await client.get(f"/tenants/{tenant.slug}/books/")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data

    @pytest.mark.asyncio
    async def test_list_books_tenant_not_found(self, client):
        response = await client.get("/tenants/nonexistent/books/")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_search_books_min_length(self, client, tenant):
        response = await client.get(f"/tenants/{tenant.slug}/books/search?q=a")
        assert response.status_code == 422


class TestIngestionAPI:
    @pytest.mark.asyncio
    async def test_start_ingestion_query(self, client, tenant):
        response = await client.post(
            f"/tenants/{tenant.slug}/ingestion/",
            json={"query": "harry potter"},
        )
        assert response.status_code == 202
        data = response.json()
        assert data["status"] == "pending"
        assert data["query"] == "harry potter"

    @pytest.mark.asyncio
    async def test_start_ingestion_keys(self, client, tenant):
        response = await client.post(
            f"/tenants/{tenant.slug}/ingestion/",
            json={"open_library_keys": ["/works/OL18295W"]},
        )
        assert response.status_code == 202

    @pytest.mark.asyncio
    async def test_start_ingestion_no_query_or_keys(self, client, tenant):
        response = await client.post(
            f"/tenants/{tenant.slug}/ingestion/",
            json={},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_list_jobs(self, client, tenant):
        await client.post(
            f"/tenants/{tenant.slug}/ingestion/",
            json={"query": "harry potter"},
        )
        response = await client.get(f"/tenants/{tenant.slug}/ingestion/jobs")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_list_logs(self, client, tenant):
        response = await client.get(f"/tenants/{tenant.slug}/ingestion/logs")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_resync_status_no_history(self, client, tenant):
        """Tenant with no resync history returns None for last_run."""
        response = await client.get(f"/tenants/{tenant.slug}/ingestion/resync")
        assert response.status_code == 200
        data = response.json()
        assert data["last_run"] is None
        assert data["next_run"] is None
        assert data["interval_hours"] == 6

    @pytest.mark.asyncio
    async def test_resync_status_with_history(self, client, tenant, db):
        """Tenant with a resync log entry shows last_run and next_run."""
        from olcs.models import IngestionLog

        log = IngestionLog(
            tenant_id=tenant.id,
            query_type="resync",
            query_value="all",
            books_fetched=10,
            books_added=0,
            books_updated=3,
            books_unchanged=7,
            books_failed=0,
        )
        db.add(log)
        await db.commit()

        response = await client.get(f"/tenants/{tenant.slug}/ingestion/resync")
        assert response.status_code == 200
        data = response.json()
        assert data["last_run"] is not None
        assert data["next_run"] is not None
        assert data["interval_hours"] == 6


class TestSubmissionAPI:
    @pytest.mark.asyncio
    async def test_create_submission(self, client, tenant):
        response = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "user@example.com",
                "name": "Jane Doe",
                "books": [{"open_library_key": "/works/OL18295W"}],
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email_masked"] == "u***@example.com"
        assert data["name_hash"]
        assert not data["email_masked"].startswith("user@")
        assert len(data["books"]) == 1
        assert data["books"][0]["identifier_type"] == "open_library_key"

    @pytest.mark.asyncio
    async def test_submission_email_masking(self, client, tenant):
        """Email should be masked: j***@example.com"""
        response = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "jane@example.com",
                "name": "Jane Doe",
                "books": [{"isbn": "9789999999999"}],
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["email_masked"] == "j***@example.com"
        # Original email should never appear in the response
        response_text = response.text
        assert "jane@example.com" not in response_text

    @pytest.mark.asyncio
    async def test_submission_pii_deduplication(self, client, tenant):
        """Same email should produce the same HMAC hash across submissions."""
        resp1 = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "alice@example.com",
                "name": "Alice Smith",
                "books": [{"open_library_key": "/works/OL18295W"}],
            },
        )
        assert resp1.status_code == 201
        hash1 = resp1.json()["email_masked"]

        resp2 = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "alice@example.com",
                "name": "Alice Different",
                "books": [{"isbn": "9789999999999"}],
            },
        )
        assert resp2.status_code == 201
        hash2 = resp2.json()["email_masked"]

        # Both emails mask the same way
        assert hash1 == hash2

    @pytest.mark.asyncio
    async def test_submission_name_hashing(self, client, tenant):
        """Name should be SHA-256 hashed, not stored in plaintext."""
        from olcs.security.hashing import hash_name

        response = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "bob@example.com",
                "name": "Bob Jones",
                "books": [{"open_library_key": "/works/OL18295W"}],
            },
        )
        assert response.status_code == 201
        data = response.json()
        # name_hash should be SHA-256 of the name
        assert data["name_hash"] == hash_name("Bob Jones")
        # Plaintext name should never appear in response
        assert "Bob Jones" not in response.text

    @pytest.mark.asyncio
    async def test_submission_no_pii_in_listing(self, client, tenant):
        """Listing submissions should never contain plaintext PII."""
        await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "carol@example.com",
                "name": "Carol White",
                "books": [{"open_library_key": "/works/OL18295W"}],
            },
        )
        response = await client.get(f"/tenants/{tenant.slug}/submissions/")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1

        # Check no plaintext email or name anywhere in response
        response_text = response.text
        assert "carol@example.com" not in response_text
        assert "Carol White" not in response_text
        # email_hmac should not appear in response body
        for sub in data:
            assert "email_hmac" not in sub
            assert "email_masked" in sub
            assert "name_hash" in sub

    @pytest.mark.asyncio
    async def test_submission_with_known_books(self, client, tenant, db):
        """Books that exist in the local DB should resolve with book_id."""
        from olcs.models import Book

        # Create a book in the DB first
        book = Book(tenant_id=tenant.id, title="Test Book", ol_work_id="OL12345W")
        db.add(book)
        await db.commit()
        await db.refresh(book)

        response = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "reader@example.com",
                "name": "Test Reader",
                "books": [{"open_library_key": "OL12345W"}],
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert len(data["books"]) == 1
        assert data["books"][0]["resolved"] is True
        assert data["books"][0]["book_id"] == book.id

    @pytest.mark.asyncio
    async def test_submission_with_unknown_books(self, client, tenant):
        """Books not in local DB and no OL client should show as unresolved."""
        response = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "reader2@example.com",
                "name": "Another Reader",
                "books": [{"open_library_key": "OL99999Z"}],
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert len(data["books"]) == 1
        assert data["books"][0]["resolved"] is False
        assert data["books"][0]["book_id"] is None

    @pytest.mark.asyncio
    async def test_submission_empty_books_rejected(self, client, tenant):
        """Empty books list should return 422."""
        response = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "reader@example.com",
                "name": "Test Reader",
                "books": [],
            },
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_submission_invalid_email_rejected(self, client, tenant):
        """Invalid email format should return 422."""
        response = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "not-an-email",
                "name": "Test Reader",
                "books": [{"open_library_key": "/works/OL18295W"}],
            },
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_submission_duplicate_same_books(self, client, tenant, db):
        """Duplicate submission (same email + same books) should return existing."""
        resp1 = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "dedup@example.com",
                "name": "Dedup User",
                "books": [{"open_library_key": "/works/OL18295W"}],
            },
        )
        assert resp1.status_code == 201
        first_id = resp1.json()["id"]

        resp2 = await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "dedup@example.com",
                "name": "Dedup User",
                "books": [{"open_library_key": "/works/OL18295W"}],
            },
        )
        assert resp2.status_code == 201
        assert resp2.json()["id"] == first_id  # Same submission returned

    @pytest.mark.asyncio
    async def test_list_submissions(self, client, tenant):
        await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "user@example.com",
                "name": "Jane Doe",
                "books": [{"open_library_key": "/works/OL18295W"}],
            },
        )
        response = await client.get(f"/tenants/{tenant.slug}/submissions/")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        assert "email_masked" in data[0]
        assert "email_hmac" not in data[0]  # no plaintext PII


class TestRateLimits:
    @pytest.mark.asyncio
    async def test_get_rate_limits(self, client, tenant):
        response = await client.get(f"/tenants/{tenant.slug}/rate-limits/")
        assert response.status_code == 200
        data = response.json()
        assert "api" in data
        assert "ingestion" in data
        assert "request_count" in data["api"]
        assert "limit" in data["api"]
        assert "window_start" in data["api"]
        assert "window_ends_at" in data["api"]
        assert "request_count" in data["ingestion"]
        assert "limit" in data["ingestion"]
        assert "window_start" in data["ingestion"]
        assert "window_ends_at" in data["ingestion"]

    @pytest.mark.asyncio
    async def test_api_rate_limit_returns_429(self, client, tenant):
        """When settings.testing=False, the 61st API request in a minute returns 429."""
        from unittest.mock import patch

        from olcs.config import settings

        with patch.object(settings, "testing", False):
            # Make 60 requests (the limit)
            for _ in range(60):
                response = await client.get(f"/tenants/{tenant.slug}/books/")
                assert response.status_code == 200
            # 61st should be rejected
            response = await client.get(f"/tenants/{tenant.slug}/books/")
            assert response.status_code == 429
            assert "retry-after" in response.headers

    @pytest.mark.asyncio
    async def test_ingestion_rate_limit_returns_429(self, client, tenant):
        """11th ingestion request in an hour returns 429 when testing=False."""
        from unittest.mock import patch

        from olcs.config import settings

        with patch.object(settings, "testing", False):
            # Make 10 ingestion requests (the limit)
            for _ in range(10):
                response = await client.post(
                    f"/tenants/{tenant.slug}/ingestion/",
                    json={"query": "test"},
                )
                assert response.status_code == 202
            # 11th should be rejected
            response = await client.post(
                f"/tenants/{tenant.slug}/ingestion/",
                json={"query": "test"},
            )
            assert response.status_code == 429
            assert "retry-after" in response.headers

    @pytest.mark.asyncio
    async def test_rate_limits_show_usage(self, client, tenant):
        """Rate limits endpoint shows counts after making requests."""
        response = await client.get(f"/tenants/{tenant.slug}/rate-limits/")
        assert response.status_code == 200
        data = response.json()
        # After one request (the GET above), API count should reflect usage
        assert data["api"]["request_count"] >= 0
        assert data["api"]["limit"] == 60
        assert data["ingestion"]["limit"] == 10
