"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-06-13
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "child_profiles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("child_id", sa.String(255), nullable=False),
        sa.Column("modality_weights", JSONB(), nullable=False, server_default="{}"),
        sa.Column("concept_mastery", JSONB(), nullable=False, server_default="{}"),
        sa.Column(
            "avg_session_depth_s", sa.Float(), nullable=False, server_default="0.0"
        ),
        sa.Column("time_of_day_pattern", JSONB(), nullable=False, server_default="{}"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_child_profiles_child_id", "child_profiles", ["child_id"], unique=True
    )

    op.create_table(
        "session_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.String(255), nullable=False),
        sa.Column("child_id", sa.String(255), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("baseline", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column(
            "engagement_timeseries", JSONB(), nullable=False, server_default="[]"
        ),
        sa.Column("intervention_log", JSONB(), nullable=False, server_default="[]"),
        sa.Column("concept_log", JSONB(), nullable=False, server_default="[]"),
        sa.Column("grade_results", JSONB(), nullable=False, server_default="[]"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_session_records_session_id", "session_records", ["session_id"], unique=True
    )
    op.create_index("ix_session_records_child_id", "session_records", ["child_id"])

    op.create_table(
        "teacher_summaries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.String(255), nullable=False),
        sa.Column("child_id", sa.String(255), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("elof_mappings", JSONB(), nullable=False, server_default="[]"),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_teacher_summaries_session_id", "teacher_summaries", ["session_id"]
    )
    op.create_index("ix_teacher_summaries_child_id", "teacher_summaries", ["child_id"])

    op.create_table(
        "parent_updates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("session_id", sa.String(255), nullable=False),
        sa.Column("child_id", sa.String(255), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_parent_updates_session_id", "parent_updates", ["session_id"])
    op.create_index("ix_parent_updates_child_id", "parent_updates", ["child_id"])


def downgrade() -> None:
    op.drop_table("parent_updates")
    op.drop_table("teacher_summaries")
    op.drop_table("session_records")
    op.drop_table("child_profiles")
