from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from olcs.db import TenantModel


class Submission(TenantModel):
    __tablename__ = "submissions"

    email_hmac: Mapped[str] = mapped_column(String(64), index=True)
    name_hash: Mapped[str] = mapped_column(String(64))
    email_masked: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)


class SubmissionBook(TenantModel):
    __tablename__ = "submission_books"

    submission_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("submissions.id"), index=True
    )
    book_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("books.id"), nullable=True
    )
    identifier_type: Mapped[str] = mapped_column(String(20))
    identifier_value: Mapped[str] = mapped_column(String(100))
