from datetime import datetime

from pydantic import BaseModel


class RateLimitRead(BaseModel):
    tenant_id: str
    api: "RateLimitRead.RateLimitEntry"
    ingestion: "RateLimitRead.RateLimitEntry"

    class RateLimitEntry(BaseModel):
        request_count: int
        limit: int
        window_start: datetime
        window_ends_at: datetime

        model_config = {"from_attributes": True}

    model_config = {"from_attributes": True}
