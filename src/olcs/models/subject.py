from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from olcs.db import TenantModel


class Subject(TenantModel):
    __tablename__ = "subjects"

    name: Mapped[str] = mapped_column(String(500), index=True)

    books: Mapped[list["Book"]] = relationship(  # noqa: F821
        secondary="book_subjects", back_populates="subjects", lazy="selectin"
    )


class BookSubject(TenantModel):
    __tablename__ = "book_subjects"

    book_id: Mapped[str] = mapped_column(String(36), ForeignKey("books.id"), index=True)
    subject_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("subjects.id"), index=True
    )
