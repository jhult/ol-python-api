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
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session


@pytest_asyncio.fixture
async def client(engine):
    from olcs.dependencies import get_db

    async def override_get_db():
        async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with async_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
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
        response = await client.post("/tenants/", json={"name": "Test Library", "slug": "test-lib"})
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

    @pytest.mark.asyncio
    async def test_list_submissions(self, client, tenant):
        await client.post(
            f"/tenants/{tenant.slug}/submissions/",
            json={
                "email": "user@example.com",
                "name": "Jane Doe",
                "books": [],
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
        assert "request_count" in data
        assert "limit" in data
        assert "window_start" in data