"""add tool roles to message role enum

Revision ID: 3500e357d277
Revises: 80e9e8d37697
Create Date: 2026-12-20 19:28:46.673435

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3500e357d277"
down_revision: str | Sequence[str] | None = "80e9e8d37697"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_ROLES = ("user", "assistant")
NEW_ROLES = ("user", "assistant", "tool_request", "tool_response")


def _sql_values(roles: tuple[str, ...]) -> str:
    return ", ".join(f"'{role}'" for role in roles)


def _role_check(roles: tuple[str, ...]) -> str:
    return f"role IN ({_sql_values(roles)})"


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            op.execute(
                "ALTER TYPE message_role ADD VALUE IF NOT EXISTS 'tool_request'"
            )
            op.execute(
                "ALTER TYPE message_role ADD VALUE IF NOT EXISTS 'tool_response'"
            )
    else:
        with op.batch_alter_table("messages") as batch_op:
            batch_op.drop_constraint(
                op.f("ck_messages_message_role"),
                type_="check",
            )
            batch_op.create_check_constraint(
                op.f("ck_messages_message_role"),
                _role_check(NEW_ROLES),
            )


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "UPDATE messages SET role = 'assistant' "
            "WHERE role::text IN ('tool_request', 'tool_response')"
        )
        op.execute("ALTER TYPE message_role RENAME TO message_role_old")
        op.execute(
            f"CREATE TYPE message_role AS ENUM ({_sql_values(OLD_ROLES)})"
        )
        op.execute(
            "ALTER TABLE messages ALTER COLUMN role TYPE message_role "
            "USING role::text::message_role"
        )
        op.execute("DROP TYPE message_role_old")
    else:
        op.execute(
            sa.text(
                "UPDATE messages SET role = 'assistant' "
                "WHERE role IN ('tool_request', 'tool_response')"
            )
        )
        with op.batch_alter_table("messages") as batch_op:
            batch_op.drop_constraint(
                op.f("ck_messages_message_role"),
                type_="check",
            )
            batch_op.create_check_constraint(
                op.f("ck_messages_message_role"),
                _role_check(OLD_ROLES),
            )
