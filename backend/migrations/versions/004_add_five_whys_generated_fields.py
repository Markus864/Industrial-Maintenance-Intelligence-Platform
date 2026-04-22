"""Add generated fields to five_whys

Revision ID: 004
Revises: 003
Create Date: 2026-04-16
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_columns = {column["name"] for column in inspector.get_columns("five_whys")}

    if "corrective_action_recommendation" not in existing_columns:
        op.add_column(
            "five_whys",
            sa.Column("corrective_action_recommendation", sa.Text(), nullable=True),
        )
    if "generated_by_model" not in existing_columns:
        op.add_column(
            "five_whys",
            sa.Column("generated_by_model", sa.String(length=100), nullable=True),
        )
    if "emaint_synced" not in existing_columns:
        op.add_column(
            "five_whys",
            sa.Column("emaint_synced", sa.Boolean(), nullable=False, server_default="false"),
        )


def downgrade() -> None:
    op.drop_column("five_whys", "emaint_synced")
    op.drop_column("five_whys", "generated_by_model")
    op.drop_column("five_whys", "corrective_action_recommendation")
