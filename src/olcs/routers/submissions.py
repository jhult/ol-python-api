from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from olcs.dependencies import PaginationParams, check_rate_limit, get_db, verify_tenant
from olcs.models import Book, Submission, SubmissionBook, Tenant
from olcs.schemas import SubmissionBookRead, SubmissionCreate, SubmissionRead
from olcs.security.hashing import hash_email, hash_name, mask_email

router = APIRouter(prefix="/tenants/{tenant_id}/submissions", tags=["submissions"])


@router.post("/", response_model=SubmissionRead, status_code=status.HTTP_201_CREATED)
async def create_submission(
    body: SubmissionCreate,
    tenant: Tenant = Depends(check_rate_limit),
    db: AsyncSession = Depends(get_db),
):
    email_hmac = hash_email(body.email)
    name_hash_val = hash_name(body.name)
    email_masked = mask_email(body.email)

    submission = Submission(
        tenant_id=tenant.id,
        email_hmac=email_hmac,
        name_hash=name_hash_val,
        email_masked=email_masked,
        status="pending",
    )
    db.add(submission)
    await db.flush()

    book_entries = []
    for identifier in body.books:
        book_id = None
        resolved = False

        if identifier.open_library_key:
            result = await db.execute(
                select(Book).where(
                    Book.ol_work_id == identifier.open_library_key,
                    Book.tenant_id == tenant.id,
                )
            )
            book = result.scalar_one_or_none()
            if book:
                book_id = book.id
                resolved = True
        elif identifier.isbn:
            from olcs.models import BookVersion

            result = await db.execute(
                select(BookVersion).where(
                    (BookVersion.isbn_10 == identifier.isbn)
                    | (BookVersion.isbn_13 == identifier.isbn),
                    BookVersion.tenant_id == tenant.id,
                )
            )
            version = result.scalar_one_or_none()
            if version:
                book_id = version.book_id
                resolved = True

        ident_type = "open_library_key" if identifier.open_library_key else "isbn"
        ident_value = identifier.open_library_key or identifier.isbn or ""

        sb = SubmissionBook(
            submission_id=submission.id,
            tenant_id=tenant.id,
            book_id=book_id,
            identifier_type=ident_type,
            identifier_value=ident_value,
        )
        db.add(sb)
        book_entries.append(
            SubmissionBookRead(
                identifier_type=ident_type,
                identifier_value=ident_value,
                book_id=book_id,
                resolved=resolved,
            )
        )

    await db.commit()
    await db.refresh(submission)

    return SubmissionRead(
        id=submission.id,
        tenant_id=submission.tenant_id,
        email_masked=submission.email_masked,
        name_hash=submission.name_hash,
        status=submission.status,
        books=book_entries,
        created_at=submission.created_at,
        updated_at=submission.updated_at,
    )


@router.get("/", response_model=list[SubmissionRead])
async def list_submissions(
    tenant: Tenant = Depends(check_rate_limit),
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Submission)
        .where(Submission.tenant_id == tenant.id)
        .order_by(Submission.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    submissions = result.scalars().all()

    response = []
    for sub in submissions:
        sb_result = await db.execute(
            select(SubmissionBook).where(SubmissionBook.submission_id == sub.id)
        )
        sb_records = sb_result.scalars().all()
        books = [
            SubmissionBookRead(
                identifier_type=sb.identifier_type,
                identifier_value=sb.identifier_value,
                book_id=sb.book_id,
                resolved=sb.book_id is not None,
            )
            for sb in sb_records
        ]
        response.append(
            SubmissionRead(
                id=sub.id,
                tenant_id=sub.tenant_id,
                email_masked=sub.email_masked,
                name_hash=sub.name_hash,
                status=sub.status,
                books=books,
                created_at=sub.created_at,
                updated_at=sub.updated_at,
            )
        )
    return response