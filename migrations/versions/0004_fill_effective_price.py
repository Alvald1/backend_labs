"""Заполнить цену продажи у старых товаров."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    products = sa.table(
        "products", sa.column("price"), sa.column("discount_price"), sa.column("effective_price")
    )
    op.execute(
        products.update()
        .where(products.c.effective_price.is_(None))
        .values(effective_price=sa.func.coalesce(products.c.discount_price, products.c.price))
    )


def downgrade() -> None:
    # После заполнения нельзя отличить перенесённые цены от записанных приложением.
    pass
