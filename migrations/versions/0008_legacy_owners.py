"""Сохранить прежних владельцев товаров и отзывов."""

import secrets

import sqlalchemy as sa
from alembic import op
from pwdlib import PasswordHash

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    connection = op.get_bind()
    password_hash = PasswordHash.recommended().hash(secrets.token_urlsafe(32))
    connection.execute(
        sa.text("""
            INSERT INTO users (id, username, password_hash, role, is_active, created_at)
            SELECT id, 'legacy-' || id::text, :password_hash, 'user', false, now()
            FROM (SELECT seller_id AS id FROM products UNION SELECT user_id FROM reviews) owners
            ON CONFLICT (id) DO NOTHING
        """),
        {"password_hash": password_hash},
    )


def downgrade() -> None:
    # Владельцы остаются до удаления таблицы users при откате 0007.
    pass
