"""Добавить цену продажи для заполнения."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.add_column("products", sa.Column("effective_price", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("products", "effective_price")
