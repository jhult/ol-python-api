from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from olcs.db import BaseModel


class Tenant(BaseModel):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(255))
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
