from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from olcs.db import TenantModel


class Submission(TenantModel):
    __tablename__ = "submissions"

    email_hmac: Mapped[str] = mapped_column(String(64), index=True)
    name_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)