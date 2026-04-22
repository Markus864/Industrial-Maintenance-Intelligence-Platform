"""
Table 3: work_orders
Sourced from eMaint CMMS. Platform adds sign-on/off timestamps,
downtime calculation, corrective action text, and 5 Whys link.
"""
import enum
from datetime import datetime
from sqlalchemy import String, DateTime, Text, Integer, ForeignKey, Enum, Numeric
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class WOStatus(str, enum.Enum):
    open = "open"
    in_progress = "in_progress"
    completed = "completed"
    closed = "closed"


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    emaint_wo_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), nullable=False, index=True)
    assigned_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[WOStatus] = mapped_column(Enum(WOStatus), default=WOStatus.open)
    description: Mapped[str | None] = mapped_column(Text)
    corrective_action_raw: Mapped[str | None] = mapped_column(Text)   # Technician's input
    corrective_action_refined: Mapped[str | None] = mapped_column(Text)  # Claude-refined
    sign_on_at: Mapped[datetime | None] = mapped_column(DateTime)
    sign_off_at: Mapped[datetime | None] = mapped_column(DateTime)
    downtime_minutes: Mapped[int | None] = mapped_column(Integer)      # Calculated on sign-off
    five_whys_triggered: Mapped[bool] = mapped_column(default=False)   # True if downtime > 120 min
    emaint_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
