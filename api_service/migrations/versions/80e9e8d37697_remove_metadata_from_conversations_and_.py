"""remove metadata from conversations and messages

Revision ID: 80e9e8d37697
Revises: 974a3c666bba
Create Date: 2026-12-20 17:06:43.798526

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.types import TypeEngine

# revision identifiers, used by Alembic.
revision: str = "80e9e8d37697"
down_revision: str | Sequence[str] | None = "974a3c666bba"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def json_type() -> TypeEngine:
    return sa.JSON().with_variant(
        postgresql.JSONB(astext_type=sa.Text()), "postgresql"
    )


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_column("messages", "metadata")
    op.drop_column("conversations", "metadata")


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column(
        "conversations",
        sa.Column(
            "metadata",
            json_type(),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
    )
    op.add_column(
        "messages",
        sa.Column(
            "metadata",
            json_type(),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
    )
