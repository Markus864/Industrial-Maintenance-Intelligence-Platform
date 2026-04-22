"""Initial schema — all 8 tables

Revision ID: 001
Revises:
Create Date: 2026-04-07
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ---- users ----
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("phone_number", sa.String(length=20), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.Enum("technician", "supervisor", "admin", "read_only", name="userrole"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("phone_number"),
    )
    op.create_index("ix_users_phone_number", "users", ["phone_number"])

    # ---- assets ----
    op.create_table(
        "assets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("emaint_asset_id", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column("plc_ip_address", sa.String(length=45), nullable=True),
        sa.Column("plc_rack", sa.Integer(), nullable=True),
        sa.Column("plc_slot", sa.Integer(), nullable=True),
        sa.Column("qr_code_url", sa.String(length=500), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("emaint_asset_id"),
    )
    op.create_index("ix_assets_emaint_asset_id", "assets", ["emaint_asset_id"])

    # ---- work_orders ----
    op.create_table(
        "work_orders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("emaint_wo_id", sa.String(length=100), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("assigned_user_id", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("open", "in_progress", "completed", "closed", name="wostatus"),
            nullable=False,
            server_default="open",
        ),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("corrective_action_raw", sa.Text(), nullable=True),
        sa.Column("corrective_action_refined", sa.Text(), nullable=True),
        sa.Column("sign_on_at", sa.DateTime(), nullable=True),
        sa.Column("sign_off_at", sa.DateTime(), nullable=True),
        sa.Column("downtime_minutes", sa.Integer(), nullable=True),
        sa.Column("five_whys_triggered", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("emaint_synced_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"]),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("emaint_wo_id"),
    )
    op.create_index("ix_work_orders_asset_id", "work_orders", ["asset_id"])
    op.create_index("ix_work_orders_emaint_wo_id", "work_orders", ["emaint_wo_id"])

    # ---- documents ----
    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column(
            "doc_type",
            sa.Enum(
                "electrical_drawing",
                "mechanical_drawing",
                "manual",
                "work_instruction",
                "past_work_order",
                "safety_document",
                "other",
                name="documenttype",
            ),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("filename", sa.String(length=500), nullable=False),
        sa.Column("storage_path", sa.String(length=1000), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("version", sa.String(length=50), nullable=True),
        sa.Column("smb_source_path", sa.String(length=1000), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("indexed_at", sa.DateTime(), nullable=True),
        sa.Column("synced_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_documents_asset_id", "documents", ["asset_id"])

    # ---- plc_events ----
    op.create_table(
        "plc_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("fault_code", sa.String(length=100), nullable=False),
        sa.Column("fault_description", sa.String(length=500), nullable=True),
        sa.Column("raw_payload", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("acknowledged", sa.Boolean(), nullable=False, server_default="false"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_plc_events_asset_id", "plc_events", ["asset_id"])
    op.create_index("ix_plc_events_occurred_at", "plc_events", ["occurred_at"])

    # ---- chatbot_sessions ----
    op.create_table(
        "chatbot_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("work_order_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("transcript", sa.Text(), nullable=True),
        sa.Column("token_usage", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["work_order_id"], ["work_orders.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_chatbot_sessions_work_order_id", "chatbot_sessions", ["work_order_id"])

    # ---- five_whys ----
    op.create_table(
        "five_whys",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("work_order_id", sa.Integer(), nullable=False),
        sa.Column("generated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("root_cause", sa.Text(), nullable=True),
        sa.Column("why_1", sa.Text(), nullable=True),
        sa.Column("why_2", sa.Text(), nullable=True),
        sa.Column("why_3", sa.Text(), nullable=True),
        sa.Column("why_4", sa.Text(), nullable=True),
        sa.Column("why_5", sa.Text(), nullable=True),
        sa.Column("emaint_report_id", sa.String(length=100), nullable=True),
        sa.Column("emaint_synced_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["work_order_id"], ["work_orders.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("work_order_id"),
    )

    # ---- document_access_logs ----
    op.create_table(
        "document_access_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("work_order_id", sa.Integer(), nullable=True),
        sa.Column("access_type", sa.String(length=50), nullable=False, server_default="view"),
        sa.Column("accessed_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["work_order_id"], ["work_orders.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_document_access_logs_document_id", "document_access_logs", ["document_id"])
    op.create_index("ix_document_access_logs_accessed_at", "document_access_logs", ["accessed_at"])


def downgrade() -> None:
    op.drop_table("document_access_logs")
    op.drop_table("five_whys")
    op.drop_table("chatbot_sessions")
    op.drop_table("plc_events")
    op.drop_table("documents")
    op.drop_table("work_orders")
    op.drop_table("assets")
    op.drop_table("users")
    op.execute("DROP TYPE IF EXISTS documenttype")
    op.execute("DROP TYPE IF EXISTS wostatus")
    op.execute("DROP TYPE IF EXISTS userrole")
