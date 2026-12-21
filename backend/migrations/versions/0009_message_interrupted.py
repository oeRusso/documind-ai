"""Answers cut by a lost connection get their own status, `interrupted` (after the first deploy).

Until now any answer closed before the end was `stopped`, so a closed tab read "Detuviste la
respuesta". Only the check constraint changes: no column, no data. The downgrade turns
`interrupted` back into `stopped`, so older code can read every row.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-21
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NAME = "ck_messages_status_valid"


def upgrade() -> None:
    op.drop_constraint(op.f(_NAME), "messages", type_="check")
    op.create_check_constraint(
        op.f(_NAME),
        "messages",
        "status IN ('complete', 'failed', 'interrupted', 'stopped', 'streaming')",
    )


def downgrade() -> None:
    op.execute("UPDATE messages SET status = 'stopped' WHERE status = 'interrupted'")
    op.drop_constraint(op.f(_NAME), "messages", type_="check")
    op.create_check_constraint(
        op.f(_NAME), "messages", "status IN ('complete', 'failed', 'stopped', 'streaming')"
    )
