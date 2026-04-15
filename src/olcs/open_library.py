"""Async client for the Open Library API."""

import httpx

OPEN_LIBRARY_BASE = "https://openlibrary.org"
USER_AGENT = "OLCS-Python-API/0.1 (olcs-python-api)"


async def search_books(query: str, limit: int = 10) -> dict:
    """Search the Open Library API for books matching a query."""
    async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}) as client:
        response = await client.get(
            f"{OPEN_LIBRARY_BASE}/search.json",
            params={"q": query, "limit": limit},
        )
        response.raise_for_status()
        return response.json()


async def get_work(work_id: str) -> dict:
    """Fetch a single work from Open Library."""
    async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}) as client:
        response = await client.get(f"{OPEN_LIBRARY_BASE}/works/{work_id}.json")
        response.raise_for_status()
        return response.json()


async def get_author(author_id: str) -> dict:
    """Fetch a single author from Open Library."""
    async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}) as client:
        response = await client.get(f"{OPEN_LIBRARY_BASE}/authors/{author_id}.json")
        response.raise_for_status()
        return response.json()