from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from olcs.db import TenantModel


class Author(TenantModel):
    __tablename__ = "authors"

    name: Mapped[str] = mapped_column(String(500))
    ol_author_id: Mapped[str | None] = mapped_column(String(50), index=True)

    books: Mapped[list["Book"]] = relationship(  # noqa: F821
        secondary="book_authors", back_populates="authors", lazy="selectin"
    )


class BookAuthor(TenantModel):
    __tablename__ = "book_authors"

    book_id: Mapped[str] = mapped_column(String(36), ForeignKey("books.id"), index=True)
    author_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("authors.id"), index=True
    )
