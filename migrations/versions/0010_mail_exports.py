"""Почта при регистрации и выгрузки каталога."""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade():
    op.add_column("users", sa.Column("email", sa.String(320)))
    op.add_column("users", sa.Column("confirmation_sent_at", sa.DateTime(timezone=True)))
    op.create_table(
        "exports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.String()),
        sa.Column("result", sa.JSON()),
    )


def downgrade():
    op.drop_table("exports")
    op.drop_column("users", "confirmation_sent_at")
    op.drop_column("users", "email")
