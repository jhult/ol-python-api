"""Tests for the Open Library API client.

All tests hit the live Open Library API. Be respectful of rate limits
(3 req/s with User-Agent header).
"""

import asyncio

import pytest

from olcs.open_library import OpenLibraryClient


@pytest.fixture
def client():
    """Create a client with default rate limiting for tests."""
    return OpenLibraryClient(min_interval=0.34)


@pytest.fixture
def fast_client():
    """Create a client with no rate limiting for timeout/error tests."""
    return OpenLibraryClient(min_interval=0.0)


class TestSearch:
    @pytest.mark.asyncio
    async def test_search_returns_results(self, client):
        async with client:
            result = await client.search("Harry Potter", limit=3)
        assert "docs" in result
        assert len(result["docs"]) > 0
        assert "numFound" in result

    @pytest.mark.asyncio
    async def test_search_empty_results(self, client):
        async with client:
            result = await client.search(
                "xyzzynonexistentbook12345", limit=3
            )
        assert result["numFound"] == 0
        assert result["docs"] == []

    @pytest.mark.asyncio
    async def test_search_includes_subjects(self, client):
        async with client:
            result = await client.search(
                "Harry Potter", fields=["key", "title", "subject"], limit=1
            )
        doc = result["docs"][0]
        assert "subject" in doc
        assert isinstance(doc["subject"], list)

    @pytest.mark.asyncio
    async def test_search_includes_author_keys(self, client):
        async with client:
            result = await client.search(
                "Harry Potter",
                fields=["key", "title", "author_name", "author_key"],
                limit=1,
            )
        doc = result["docs"][0]
        assert "author_name" in doc
        assert "author_key" in doc


class TestGetWork:
    @pytest.mark.asyncio
    async def test_get_work(self, client):
        async with client:
            work = await client.get_work("OL82563W")
        assert work["key"] == "/works/OL82563W"
        assert "title" in work
        assert "subjects" in work

    @pytest.mark.asyncio
    async def test_get_work_not_found(self, client):
        async with client:
            result = await client.get_work("OL999999999W")
        assert result is None

    @pytest.mark.asyncio
    async def test_get_work_description_can_be_string(self, client):
        async with client:
            work = await client.get_work("OL82563W")
        desc = work.get("description")
        if desc is not None:
            assert isinstance(desc, (str, dict))


class TestGetAuthor:
    @pytest.mark.asyncio
    async def test_get_author(self, client):
        async with client:
            author = await client.get_author("OL23919A")
        assert author["name"] == "J. K. Rowling"
        assert author["key"] == "/authors/OL23919A"

    @pytest.mark.asyncio
    async def test_get_author_not_found(self, client):
        async with client:
            result = await client.get_author("OL999999999A")
        assert result is None


class TestGetEditionByISBN:
    @pytest.mark.asyncio
    async def test_get_edition_by_isbn(self, client):
        async with client:
            edition = await client.get_edition_by_isbn("9780743273565")
        assert edition is not None
        assert "title" in edition
        assert "works" in edition

    @pytest.mark.asyncio
    async def test_get_edition_by_isbn_not_found(self, client):
        async with client:
            result = await client.get_edition_by_isbn("9789999999999")
        assert result is None


class TestTimeout:
    @pytest.mark.asyncio
    async def test_timeout_raises_error(self, fast_client):
        fast_client._timeout = 0.001
        with pytest.raises(Exception):
            async with fast_client:
                await fast_client.search("Harry Potter", limit=1)


class TestCoverURL:
    def test_cover_url_small(self):
        url = OpenLibraryClient.cover_url(12345, "S")
        assert url == "https://covers.openlibrary.org/b/id/12345-S.jpg"

    def test_cover_url_medium(self):
        url = OpenLibraryClient.cover_url(12345, "M")
        assert url == "https://covers.openlibrary.org/b/id/12345-M.jpg"

    def test_cover_url_large(self):
        url = OpenLibraryClient.cover_url(12345, "L")
        assert url == "https://covers.openlibrary.org/b/id/12345-L.jpg"

    def test_cover_url_default_is_medium(self):
        url = OpenLibraryClient.cover_url(12345)
        assert url == "https://covers.openlibrary.org/b/id/12345-M.jpg"


class TestNormalizeSubjects:
    def test_cap_at_20(self):
        subjects = [f"subject_{i}" for i in range(100)]
        result = OpenLibraryClient.normalize_subjects(subjects)
        assert len(result) == 20

    def test_deduplicate_case_insensitive(self):
        subjects = ["Fiction", "fiction", "FICTION", "Science"]
        result = OpenLibraryClient.normalize_subjects(subjects)
        assert len(result) == 2
        assert "fiction" in result
        assert "science" in result

    def test_remove_series_prefix(self):
        subjects = ["series:Harry_Potter", "Ghosts", "Magic"]
        result = OpenLibraryClient.normalize_subjects(subjects)
        assert "series:harry_potter" not in result
        assert "ghosts" in result

    def test_empty_subjects(self):
        result = OpenLibraryClient.normalize_subjects([])
        assert result == []

    def test_none_subjects(self):
        result = OpenLibraryClient.normalize_subjects(None)
        assert result == []

    def test_strip_whitespace(self):
        subjects = ["  Fiction  ", " Science "]
        result = OpenLibraryClient.normalize_subjects(subjects)
        assert result == ["fiction", "science"]


class TestNormalizeDescription:
    def test_string_description(self):
        result = OpenLibraryClient.normalize_description("A great book")
        assert result == "A great book"

    def test_object_description(self):
        result = OpenLibraryClient.normalize_description(
            {"type": "/type/text", "value": "A great book"}
        )
        assert result == "A great book"

    def test_none_description(self):
        result = OpenLibraryClient.normalize_description(None)
        assert result is None

    def test_nested_value(self):
        result = OpenLibraryClient.normalize_description(
            {"value": "Another description"}
        )
        assert result == "Another description"