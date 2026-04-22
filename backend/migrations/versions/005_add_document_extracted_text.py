"""Add extracted_text to documents

Revision ID: 005
Revises: 004
Create Date: 2026-04-17
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_columns = {column["name"] for column in inspector.get_columns("documents")}
    if "extracted_text" not in existing_columns:
        op.add_column(
            "documents",
            sa.Column("extracted_text", sa.Text(), nullable=True),
        )


def downgrade() -> None:
    op.drop_column("documents", "extracted_text")
