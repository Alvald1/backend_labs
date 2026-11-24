"""Журнал товаров и защита от повторной записи."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.create_table(
        "product_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=10), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product_events")),
    )
    op.create_unique_constraint(
        op.f("uq_products_seller_id_category_id_name"),
        "products",
        ["seller_id", "category_id", "name"],
    )


def downgrade() -> None:
    op.drop_constraint(op.f("uq_products_seller_id_category_id_name"), "products", type_="unique")
    op.drop_table("product_events")
