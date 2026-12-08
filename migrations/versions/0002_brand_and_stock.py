"""brand_and_stock."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.add_column("products", sa.Column("brand", sa.String(length=80), nullable=True))

    op.create_check_constraint(op.f("ck_products_stock_nonnegative"), "products", "stock >= 0")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_products_stock_nonnegative"), "products", type_="check")
    op.drop_column("products", "brand")
