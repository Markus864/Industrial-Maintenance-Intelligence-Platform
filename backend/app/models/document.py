"""
Table 4: documents
PDFs synced from intranet SMB share.
Indexed for semantic search via pgvector.
"""
import enum
from datetime import datetime
from sqlalchemy import String, DateTime, Text, Integer, ForeignKey, Enum, BigInteger
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class DocumentType(str, enum.Enum):
    electrical_drawing = "electrical_drawing"
    mechanical_drawing = "mechanical_drawing"
    manual = "manual"
    work_instruction = "work_instruction"
    past_work_order = "past_work_order"
    safety_document = "safety_document"
    fault_log = "fault_log"
    other = "other"


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), nullable=False, index=True)
    doc_type: Mapped[DocumentType] = mapped_column(Enum(DocumentType), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    version: Mapped[str | None] = mapped_column(String(50))
    smb_source_path: Mapped[str | None] = mapped_column(String(1000))  # Original SMB path
    content_hash: Mapped[str | None] = mapped_column(String(64))        # SHA-256 for change detection
    extracted_text: Mapped[str | None] = mapped_column(Text)            # Demo retrieval corpus
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime)       # pgvector indexing
    synced_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
