"""Сделать цену продажи обязательной."""

from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.alter_column("products", "effective_price", nullable=False)


def downgrade() -> None:
    op.alter_column("products", "effective_price", nullable=True)
