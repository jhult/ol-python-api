from datetime import UTC, datetime

from pydantic import BaseModel


class RateLimitRead(BaseModel):
    tenant_id: str
    request_count: int
    limit: int
    window_start: datetime
    window_ends_at: datetime

    model_config = {"from_attributes": True}