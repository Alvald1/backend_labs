"""Внешние ключи владельцев, сессии входа и доступ к товарам."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    op.create_foreign_key("fk_products_seller_id_users", "products", "users", ["seller_id"], ["id"])
    op.create_foreign_key("fk_reviews_user_id_users", "reviews", "users", ["user_id"], ["id"])
    op.create_table(
        "login_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("refresh_jti", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "product_access",
        sa.Column(
            "product_id",
            sa.Uuid(),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("level", sa.String(4), nullable=False),
        sa.CheckConstraint("level IN ('read', 'edit')", name="valid_level"),
    )


def downgrade() -> None:
    op.drop_table("product_access")
    op.drop_table("login_sessions")
    op.drop_constraint("fk_reviews_user_id_users", "reviews", type_="foreignkey")
    op.drop_constraint("fk_products_seller_id_users", "products", type_="foreignkey")
