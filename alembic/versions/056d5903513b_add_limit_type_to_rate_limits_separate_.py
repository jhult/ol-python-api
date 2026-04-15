"""add limit_type to rate_limits separate api and ingestion

Revision ID: 056d5903513b
Revises: 6af8a163257d
Create Date: 2026-04-15 16:11:28.996527
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "056d5903513b"
down_revision: Union[str, None] = "6af8a163257d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("rate_limits") as batch_op:
        batch_op.add_column(
            sa.Column("limit_type", sa.String(length=20), server_default="api", nullable=False)
        )
        batch_op.alter_column("tenant_id", existing_type=sa.String(length=36), unique=False)
        batch_op.create_unique_constraint("uq_rate_limits_tenant_type", ["tenant_id", "limit_type"])


def downgrade() -> None:
    with op.batch_alter_table("rate_limits") as batch_op:
        batch_op.drop_constraint("uq_rate_limits_tenant_type", type_="unique")
        batch_op.alter_column("tenant_id", existing_type=sa.String(length=36), unique=True)
        batch_op.drop_column("limit_type")