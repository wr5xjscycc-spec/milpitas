"""add child profile streak xp

Revision ID: 0002
Revises: 0001
Create Date: 2026-06-13
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "child_profiles",
        sa.Column("total_xp", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "child_profiles",
        sa.Column("streak_days", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "child_profiles",
        sa.Column("last_session_date", sa.String(length=20), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("child_profiles", "last_session_date")
    op.drop_column("child_profiles", "streak_days")
    op.drop_column("child_profiles", "total_xp")
