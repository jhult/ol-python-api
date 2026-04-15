from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from olcs.dependencies import PaginationParams, check_rate_limit, get_db
from olcs.models import (
    Author,
    Book,
    BookAuthor,
    BookSubject,
    BookVersion,
    Subject,
    Tenant,
)
from olcs.schemas import (
    AuthorBriefRead,
    BookDetailRead,
    BookListRead,
    BookRead,
    BookVersionRead,
    SubjectBriefRead,
    VersionDiffResponse,
)

router = APIRouter(prefix="/tenants/{tenant_id}/books", tags=["books"])


@router.get("/", response_model=BookListRead)
async def list_books(
    tenant: Tenant = Depends(check_rate_limit),
    pagination: PaginationParams = Depends(),
    author: str | None = Query(None),
    subject: str | None = Query(None),
    year_from: int | None = Query(None),
    year_to: int | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    query = select(Book).where(Book.tenant_id == tenant.id)

    if author:
        query = (
            query.join(BookAuthor, BookAuthor.book_id == Book.id)
            .join(Author, BookAuthor.author_id == Author.id)
            .where(Author.name.ilike(f"%{author}%"))
        )

    if subject:
        query = (
            query.join(BookSubject, BookSubject.book_id == Book.id)
            .join(Subject, BookSubject.subject_id == Subject.id)
            .where(Subject.name.ilike(f"%{subject}%"))
        )

    if year_from or year_to:
        version_subquery = select(BookVersion.book_id).where()
        if year_from:
            version_subquery = version_subquery.where(
                BookVersion.publish_year >= year_from
            )
        if year_to:
            version_subquery = version_subquery.where(
                BookVersion.publish_year <= year_to
            )
        query = query.where(
            Book.id.in_(
                select(BookVersion.book_id).where(
                    (BookVersion.publish_year >= (year_from or 0))
                    if year_from
                    else True,
                    (BookVersion.publish_year <= (year_to or 9999))
                    if year_to
                    else True,
                )
            )
        )

    total_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_result.scalar() or 0

    result = await db.execute(query.offset(pagination.offset).limit(pagination.limit))
    books = result.scalars().all()

    return BookListRead(
        items=[BookRead.model_validate(b) for b in books],
        total=total,
        offset=pagination.offset,
        limit=pagination.limit,
    )


@router.get("/search", response_model=BookListRead)
async def search_books(
    q: str = Query(..., min_length=2),
    tenant: Tenant = Depends(check_rate_limit),
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
):
    pattern = f"%{q}%"
    query = (
        select(Book)
        .where(Book.tenant_id == tenant.id)
        .where(
            Book.id.in_(
                select(Book.id).where(Book.title.ilike(pattern))
                | Book.id.in_(
                    select(BookAuthor.book_id)
                    .join(Author, BookAuthor.author_id == Author.id)
                    .where(Author.name.ilike(pattern))
                )
            )
        )
    )

    total_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_result.scalar() or 0

    result = await db.execute(query.offset(pagination.offset).limit(pagination.limit))
    books = result.scalars().all()

    return BookListRead(
        items=[BookRead.model_validate(b) for b in books],
        total=total,
        offset=pagination.offset,
        limit=pagination.limit,
    )


@router.get("/{book_id}", response_model=BookDetailRead)
async def get_book(
    book_id: str,
    tenant: Tenant = Depends(check_rate_limit),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Book).where(Book.id == book_id, Book.tenant_id == tenant.id)
    )
    book = result.scalar_one_or_none()
    if not book:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Book not found"
        )

    versions_result = await db.execute(
        select(BookVersion)
        .where(BookVersion.book_id == book_id, BookVersion.tenant_id == tenant.id)
        .order_by(BookVersion.created_at)
    )
    versions = versions_result.scalars().all()

    authors_result = await db.execute(
        select(Author)
        .join(BookAuthor, BookAuthor.author_id == Author.id)
        .where(BookAuthor.book_id == book_id, BookAuthor.tenant_id == tenant.id)
    )
    authors = authors_result.scalars().all()

    subjects_result = await db.execute(
        select(Subject)
        .join(BookSubject, BookSubject.subject_id == Subject.id)
        .where(BookSubject.book_id == book_id, BookSubject.tenant_id == tenant.id)
    )
    subjects = subjects_result.scalars().all()

    return BookDetailRead(
        id=book.id,
        tenant_id=book.tenant_id,
        title=book.title,
        ol_work_id=book.ol_work_id,
        versions=[BookVersionRead.model_validate(v) for v in versions],
        authors=[
            AuthorBriefRead(id=a.id, name=a.name, ol_author_id=a.ol_author_id)
            for a in authors
        ],
        subjects=[SubjectBriefRead(id=s.id, name=s.name) for s in subjects],
        created_at=book.created_at,
        updated_at=book.updated_at,
    )


@router.get(
    "/{book_id}/versions/{v1_id}/diff/{v2_id}", response_model=VersionDiffResponse
)
async def diff_versions(
    book_id: str,
    v1_id: str,
    v2_id: str,
    tenant: Tenant = Depends(check_rate_limit),
    db: AsyncSession = Depends(get_db),
):
    v1_result = await db.execute(
        select(BookVersion).where(
            BookVersion.id == v1_id,
            BookVersion.book_id == book_id,
            BookVersion.tenant_id == tenant.id,
        )
    )
    v1 = v1_result.scalar_one_or_none()
    if not v1:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Version not found"
        )

    v2_result = await db.execute(
        select(BookVersion).where(
            BookVersion.id == v2_id,
            BookVersion.book_id == book_id,
            BookVersion.tenant_id == tenant.id,
        )
    )
    v2 = v2_result.scalar_one_or_none()
    if not v2:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Version not found"
        )

    diff_fields = [
        "title",
        "subtitle",
        "description",
        "publisher",
        "publish_year",
        "isbn_10",
        "isbn_13",
        "cover_url",
    ]
    diffs = []
    for field in diff_fields:
        val1 = getattr(v1, field)
        val2 = getattr(v2, field)
        if val1 != val2:
            diffs.append({"field": field, "from_value": val1, "to_value": val2})

    return VersionDiffResponse(
        version_1=BookVersionRead.model_validate(v1),
        version_2=BookVersionRead.model_validate(v2),
        diffs=diffs,
    )
