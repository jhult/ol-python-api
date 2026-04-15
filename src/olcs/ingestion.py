"""Ingestion service: fetch from Open Library, upsert books, create logs."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from olcs.models import (
    Author,
    Book,
    BookAuthor,
    BookSubject,
    BookVersion,
    IngestionLog,
    Subject,
)
from olcs.open_library import OpenLibraryClient

logger = logging.getLogger(__name__)


class IngestionService:
    """Fetch books from Open Library and upsert into the database."""

    def __init__(self, db: AsyncSession, client: OpenLibraryClient):
        self.db = db
        self.client = client

    async def ingest_by_author(
        self, tenant_id: str, author_name: str, job_id: str | None = None
    ) -> IngestionLog:
        """Search OL by author name, upsert books, and create a log."""
        errors: list[str] = []
        books_fetched = 0
        books_added = 0
        books_updated = 0
        books_unchanged = 0

        try:
            search_result = await self.client.search(f"author:{author_name}", limit=20)
            docs = search_result.get("docs", [])
            books_fetched = len(docs)

            for doc in docs:
                try:
                    result = await self._upsert_work(doc, tenant_id, errors)
                    if result == "added":
                        books_added += 1
                    elif result == "updated":
                        books_updated += 1
                    elif result == "unchanged":
                        books_unchanged += 1
                except Exception as e:
                    error_msg = f"Error upserting {doc.get('key', 'unknown')}: {e}"
                    logger.error(error_msg)
                    errors.append(error_msg)
                    books_fetched = max(0, books_fetched)
        except Exception as e:
            errors.append(f"Error searching for author '{author_name}': {e}")
            logger.error("Ingestion failed for author %s: %s", author_name, e)

        log = IngestionLog(
            tenant_id=tenant_id,
            job_id=job_id,
            query_type="author",
            query_value=author_name,
            books_fetched=books_fetched,
            books_added=books_added,
            books_updated=books_updated,
            books_unchanged=books_unchanged,
            books_failed=len(errors),
            error_messages=errors if errors else None,
        )
        self.db.add(log)
        await self.db.commit()
        await self.db.refresh(log)
        return log

    async def ingest_by_subject(
        self, tenant_id: str, subject: str, job_id: str | None = None
    ) -> IngestionLog:
        """Search OL by subject, upsert books, and create a log."""
        errors: list[str] = []
        books_fetched = 0
        books_added = 0
        books_updated = 0
        books_unchanged = 0

        try:
            search_result = await self.client.search(f"subject:{subject}", limit=20)
            docs = search_result.get("docs", [])
            books_fetched = len(docs)

            for doc in docs:
                try:
                    result = await self._upsert_work(doc, tenant_id, errors)
                    if result == "added":
                        books_added += 1
                    elif result == "updated":
                        books_updated += 1
                    elif result == "unchanged":
                        books_unchanged += 1
                except Exception as e:
                    error_msg = f"Error upserting {doc.get('key', 'unknown')}: {e}"
                    logger.error(error_msg)
                    errors.append(error_msg)
        except Exception as e:
            errors.append(f"Error searching for subject '{subject}': {e}")
            logger.error("Ingestion failed for subject %s: %s", subject, e)

        log = IngestionLog(
            tenant_id=tenant_id,
            job_id=job_id,
            query_type="subject",
            query_value=subject,
            books_fetched=books_fetched,
            books_added=books_added,
            books_updated=books_updated,
            books_unchanged=books_unchanged,
            books_failed=len(errors),
            error_messages=errors if errors else None,
        )
        self.db.add(log)
        self.db.commit()
        await self.db.refresh(log)
        return log

    async def _upsert_work(self, doc: dict, tenant_id: str, errors: list[str]) -> str:
        """Upsert a single work from a search result doc.

        Returns "added", "updated", or "unchanged".
        """
        ol_key = doc.get("key", "")
        if not ol_key:
            errors.append("Search result missing key")
            return "unchanged"

        ol_work_id = ol_key.replace("/works/", "")
        title = doc.get("title", "Unknown")

        # Check if book already exists
        result = await self.db.execute(
            select(Book).where(
                Book.ol_work_id == ol_work_id, Book.tenant_id == tenant_id
            )
        )
        existing_book = result.scalar_one_or_none()

        # Fetch full work details for subjects
        work_detail = await self.client.get_work(ol_work_id)
        subjects_raw = []
        if work_detail:
            subjects_raw = work_detail.get("subjects", [])

        normalized_subjects = OpenLibraryClient.normalize_subjects(subjects_raw)

        # Determine cover URL
        cover_id = None
        covers = work_detail.get("covers", []) if work_detail else []
        if covers:
            # Use first valid cover ID
            for cid in covers:
                if cid != -1:
                    cover_id = cid
                    break
        cover_url = OpenLibraryClient.cover_url(cover_id) if cover_id else None

        # Get publisher and publish year from search result
        publishers = doc.get("publisher", [])
        publisher = publishers[0] if publishers else None
        publish_year = doc.get("first_publish_year")

        # Get description from work detail
        description = None
        if work_detail:
            description = OpenLibraryClient.normalize_description(
                work_detail.get("description")
            )

        # Get ISBNs
        isbns = doc.get("isbn", [])
        isbn_10 = None
        isbn_13 = None
        for isbn in isbns:
            if len(isbn) == 13 and isbn.startswith(("978", "979")):
                isbn_13 = isbn
            elif len(isbn) == 10:
                isbn_10 = isbn

        if existing_book:
            # Check if anything changed
            existing_result = await self.db.execute(
                select(BookVersion)
                .where(BookVersion.book_id == existing_book.id)
                .order_by(BookVersion.created_at.desc())
                .limit(1)
            )
            latest_version = existing_result.scalar_one_or_none()

            version_data = {
                "title": title,
                "publisher": publisher,
                "publish_year": publish_year,
                "isbn_10": isbn_10,
                "isbn_13": isbn_13,
                "cover_url": cover_url,
                "description": description,
                "raw_data": work_detail,
            }

            if latest_version and self._version_changed(latest_version, version_data):
                # Create new version with changes
                new_version = BookVersion(
                    tenant_id=tenant_id,
                    book_id=existing_book.id,
                    **version_data,
                )
                self.db.add(new_version)
                # Update subjects
                await self._sync_subjects(
                    existing_book.id, tenant_id, normalized_subjects
                )
                # Update authors
                author_names = doc.get("author_name", [])
                author_keys = doc.get("author_key", [])
                await self._sync_authors(
                    existing_book.id, tenant_id, author_names, author_keys, errors
                )
                await self.db.commit()
                return "updated"
            else:
                return "unchanged"
        else:
            # Create new book and first version
            book = Book(
                tenant_id=tenant_id,
                title=title,
                ol_work_id=ol_work_id,
            )
            self.db.add(book)
            await self.db.flush()

            version = BookVersion(
                tenant_id=tenant_id,
                book_id=book.id,
                title=title,
                publisher=publisher,
                publish_year=publish_year,
                isbn_10=isbn_10,
                isbn_13=isbn_13,
                cover_url=cover_url,
                description=description,
                raw_data=work_detail,
            )
            self.db.add(version)

            # Add subjects
            await self._sync_subjects(book.id, tenant_id, normalized_subjects)

            # Add authors
            author_names = doc.get("author_name", [])
            author_keys = doc.get("author_key", [])
            await self._sync_authors(
                book.id, tenant_id, author_names, author_keys, errors
            )

            await self.db.commit()
            return "added"

    def _version_changed(self, version: BookVersion, data: dict) -> bool:
        """Check if any tracked fields changed between a version and new data."""
        for field in [
            "title",
            "publisher",
            "publish_year",
            "isbn_10",
            "isbn_13",
            "cover_url",
        ]:
            old_val = getattr(version, field, None)
            new_val = data.get(field)
            if old_val != new_val:
                return True
        return False

    async def _sync_subjects(
        self, book_id: str, tenant_id: str, subject_names: list[str]
    ) -> None:
        """Sync subjects for a book (add new, don't remove existing)."""
        for name in subject_names:
            result = await self.db.execute(
                select(Subject).where(
                    Subject.name == name, Subject.tenant_id == tenant_id
                )
            )
            subject = result.scalar_one_or_none()
            if not subject:
                subject = Subject(name=name, tenant_id=tenant_id)
                self.db.add(subject)
                await self.db.flush()

            # Check if association already exists
            assoc_result = await self.db.execute(
                select(BookSubject).where(
                    BookSubject.book_id == book_id,
                    BookSubject.subject_id == subject.id,
                    BookSubject.tenant_id == tenant_id,
                )
            )
            if not assoc_result.scalar_one_or_none():
                assoc = BookSubject(
                    book_id=book_id,
                    subject_id=subject.id,
                    tenant_id=tenant_id,
                )
                self.db.add(assoc)

    async def _sync_authors(
        self,
        book_id: str,
        tenant_id: str,
        author_names: list[str],
        author_keys: list[str],
        errors: list[str],
    ) -> None:
        """Sync authors for a book, resolving missing names via API."""
        for i, name in enumerate(author_names[:20]):  # Cap at 20 authors
            key = author_keys[i] if i < len(author_keys) else None
            ol_author_id = key

            # If name is missing, try to resolve via API
            if (not name or name.strip() == "") and key:
                try:
                    author_detail = await self.client.get_author(key)
                    if author_detail:
                        name = author_detail.get("name", "Unknown")
                except Exception as e:
                    errors.append(f"Failed to resolve author {key}: {e}")
                    name = "Unknown"

            if not name:
                continue

            # Find or create author
            result = await self.db.execute(
                select(Author).where(
                    Author.ol_author_id == ol_author_id,
                    Author.tenant_id == tenant_id,
                )
            )
            author = result.scalar_one_or_none()
            if not author:
                author = Author(
                    name=name,
                    ol_author_id=ol_author_id,
                    tenant_id=tenant_id,
                )
                self.db.add(author)
                await self.db.flush()

            # Check if association already exists
            assoc_result = await self.db.execute(
                select(BookAuthor).where(
                    BookAuthor.book_id == book_id,
                    BookAuthor.author_id == author.id,
                    BookAuthor.tenant_id == tenant_id,
                )
            )
            if not assoc_result.scalar_one_or_none():
                assoc = BookAuthor(
                    book_id=book_id,
                    author_id=author.id,
                    tenant_id=tenant_id,
                )
                self.db.add(assoc)
