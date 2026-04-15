from datetime import UTC, datetime

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from olcs.db import BaseModel


class RateLimit(BaseModel):
    __tablename__ = "rate_limits"
    __table_args__ = (
        UniqueConstraint("tenant_id", "limit_type", name="uq_rate_limits_tenant_type"),
    )

    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    limit_type: Mapped[str] = mapped_column(String(20), default="api")
    request_count: Mapped[int] = mapped_column(default=0)
    window_start: Mapped[datetime]