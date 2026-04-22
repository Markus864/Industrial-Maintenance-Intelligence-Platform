"""Add fault_log value to documenttype enum

Revision ID: 003
Revises: 002
Create Date: 2026-04-15
"""
from alembic import op

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE documenttype ADD VALUE IF NOT EXISTS 'fault_log'")


def downgrade() -> None:
    # PostgreSQL does not support removing enum values
    pass
