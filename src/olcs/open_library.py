"""Async client for the Open Library API with rate limiting and exponential backoff."""

import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)

OPEN_LIBRARY_BASE = "https://openlibrary.org"
USER_AGENT = "OLCS-Python-API/0.1 (https://github.com/jhult/olcs-python-api)"
MAX_RETRIES = 3


class OpenLibraryError(Exception):
    """Raised when the Open Library API request fails after max retries."""


class OpenLibraryClient:
    """Async client for the Open Library API.

    Implements rate limiting (min interval between requests) and
    exponential backoff on 5xx/timeout errors.
    """

    def __init__(self, min_interval: float = 0.33, max_retries: int = MAX_RETRIES):
        self._min_interval = min_interval
        self._max_retries = max_retries
        self._client: httpx.AsyncClient | None = None
        self._last_request_time: float = 0.0
        self._lock = asyncio.Lock()
        self._timeout = 30.0

    async def __aenter__(self):
        self._client = httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT},
            timeout=httpx.Timeout(self._timeout),
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._client:
            await self._client.aclose()
            self._client = None

    async def _request(self, url: str, params: dict | None = None) -> dict | None:
        """Make a rate-limited request with exponential backoff."""
        for attempt in range(self._max_retries):
            async with self._lock:
                now = asyncio.get_event_loop().time()
                elapsed = now - self._last_request_time
                if elapsed < self._min_interval:
                    await asyncio.sleep(self._min_interval - elapsed)
                self._last_request_time = asyncio.get_event_loop().time()

            try:
                response = await self._client.get(url, params=params)
            except httpx.TimeoutException as exc:
                if attempt < self._max_retries - 1:
                    wait = 2**attempt
                    logger.warning("Timeout requesting %s, retrying in %ds", url, wait)
                    await asyncio.sleep(wait)
                    continue
                raise OpenLibraryError(
                    f"Timeout requesting {url} after {self._max_retries} attempts"
                ) from exc

            if response.status_code == 404:
                return None

            if response.status_code >= 500:
                if attempt < self._max_retries - 1:
                    wait = 2**attempt
                    logger.warning(
                        "Server error %d for %s, retrying in %ds",
                        response.status_code,
                        url,
                        wait,
                    )
                    await asyncio.sleep(wait)
                    continue
                raise OpenLibraryError(
                    f"Server error {response.status_code} for {url} "
                    f"after {self._max_retries} attempts"
                )

            response.raise_for_status()
            return response.json()

        raise OpenLibraryError(f"Max retries exceeded for {url}")

    async def search(
        self,
        query: str,
        fields: list[str] | None = None,
        limit: int = 10,
        offset: int = 0,
    ) -> dict:
        """Search the Open Library API. Returns empty docs list if no results."""
        default_fields = [
            "key",
            "title",
            "author_name",
            "author_key",
            "subject",
            "cover_edition_key",
            "first_publish_year",
            "isbn",
            "publisher",
        ]
        params = {
            "q": query,
            "fields": ",".join(fields or default_fields),
            "limit": limit,
            "offset": offset,
        }
        result = await self._request(f"{OPEN_LIBRARY_BASE}/search.json", params=params)
        if result is None:
            return {"numFound": 0, "docs": []}
        return result

    async def get_work(self, work_id: str) -> dict | None:
        """Fetch a work by its OL ID (e.g., 'OL82563W'). Returns None if not found."""
        return await self._request(f"{OPEN_LIBRARY_BASE}/works/{work_id}.json")

    async def get_author(self, author_id: str) -> dict | None:
        """Fetch an author by OL ID. Returns None if not found."""
        return await self._request(f"{OPEN_LIBRARY_BASE}/authors/{author_id}.json")

    async def get_edition_by_isbn(self, isbn: str) -> dict | None:
        """Fetch an edition by ISBN. Returns None if not found."""
        return await self._request(f"{OPEN_LIBRARY_BASE}/isbn/{isbn}.json")

    @staticmethod
    def cover_url(cover_id: int | None, size: str = "M") -> str | None:
        """Construct a cover image URL from a cover ID.

        Args:
            cover_id: Cover ID from the API (integer). Can be None.
            size: One of 'S' (small), 'M' (medium), 'L' (large).

        Returns:
            Cover URL string, or None if cover_id is None or -1.
        """
        if cover_id is None or cover_id == -1:
            return None
        return f"https://covers.openlibrary.org/b/id/{cover_id}-{size}.jpg"

    @staticmethod
    def normalize_subjects(
        subjects: list[str] | None, max_count: int = 20
    ) -> list[str]:
        """Normalize and deduplicate subjects, capped at max_count.

        - Lowercases for deduplication
        - Strips whitespace
        - Removes 'series:' prefix entries
        - Deduplicates case-insensitively (keeps first occurrence)
        - Caps at max_count
        """
        if not subjects:
            return []

        seen = set()
        result = []
        for subject in subjects:
            normalized = subject.strip().lower()
            if not normalized or normalized.startswith("series:"):
                continue
            if normalized not in seen:
                seen.add(normalized)
                result.append(normalized)
            if len(result) >= max_count:
                break
        return result

    @staticmethod
    def normalize_description(desc: str | dict | None) -> str | None:
        """Normalize the polymorphic description field.

        OL returns description as either a plain string or
        {"type": "/type/text", "value": "..."}.
        """
        if desc is None:
            return None
        if isinstance(desc, str):
            return desc
        if isinstance(desc, dict):
            return desc.get("value")
        return str(desc)
