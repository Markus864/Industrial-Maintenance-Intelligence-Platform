"""
Table 6: chatbot_sessions
Full transcript of each AI chatbot interaction.
Linked to Work Order and User for audit trail.
All document citations logged.
"""
from datetime import datetime
from sqlalchemy import String, DateTime, Text, Integer, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class ChatbotSession(Base):
    __tablename__ = "chatbot_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    messages: Mapped[dict | None] = mapped_column(JSON)                 # Full message history
    citations: Mapped[dict | None] = mapped_column(JSON)                # Document references used
    web_searches_performed: Mapped[int] = mapped_column(default=0)
    claude_model: Mapped[str | None] = mapped_column(String(100))
    prompt_tokens: Mapped[int] = mapped_column(default=0)
    completion_tokens: Mapped[int] = mapped_column(default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
