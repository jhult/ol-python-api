from datetime import UTC, datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from olcs.db import BaseModel


class RateLimit(BaseModel):
    __tablename__ = "rate_limits"

    tenant_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    request_count: Mapped[int] = mapped_column(default=0)
    window_start: Mapped[datetime]