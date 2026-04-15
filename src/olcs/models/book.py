from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from olcs.db import TenantModel


class Book(TenantModel):
    __tablename__ = "books"

    title: Mapped[str] = mapped_column(String(500))
    ol_work_id: Mapped[str | None] = mapped_column(String(50), index=True)

    versions: Mapped[list["BookVersion"]] = relationship(  # noqa: F821
        back_populates="book", lazy="selectin"
    )
    authors: Mapped[list["Author"]] = relationship(  # noqa: F821
        secondary="book_authors", back_populates="books", lazy="selectin"
    )
    subjects: Mapped[list["Subject"]] = relationship(  # noqa: F821
        secondary="book_subjects", back_populates="books", lazy="selectin"
    )


class BookVersion(TenantModel):
    __tablename__ = "book_versions"

    book_id: Mapped[str] = mapped_column(String(36), ForeignKey("books.id"), index=True)
    title: Mapped[str] = mapped_column(String(500))
    subtitle: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)
    publisher: Mapped[str | None] = mapped_column(String(255))
    publish_year: Mapped[int | None]
    isbn_10: Mapped[str | None] = mapped_column(String(20))
    isbn_13: Mapped[str | None] = mapped_column(String(20))
    cover_url: Mapped[str | None] = mapped_column(String(500))
    raw_data: Mapped[dict | None] = mapped_column(JSON)

    book = relationship("Book", back_populates="versions", lazy="selectin")
