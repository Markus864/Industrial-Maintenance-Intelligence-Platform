"""
Document indexing task for the demo environment.

This is not full pgvector retrieval yet. It extracts plain text from stored PDFs so
the chatbot can ground responses in real synced/uploaded asset documents.
"""
import asyncio
from datetime import datetime
from io import BytesIO
from pathlib import Path

import structlog
from pypdf import PdfReader
from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.document import Document
from app.tasks.celery_app import celery_app

logger = structlog.get_logger()
_MAX_EXTRACTED_TEXT_CHARS = 40000


def _extract_text_from_pdf(storage_path: str) -> str:
    reader = PdfReader(storage_path)
    parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            parts.append(text.strip())
    return "\n\n".join(parts)


def _extract_text_from_file(storage_path: str) -> str:
    suffix = Path(storage_path).suffix.lower()
    if suffix == ".pdf":
        return _extract_text_from_pdf(storage_path)

    raw = Path(storage_path).read_bytes()
    return raw.decode("utf-8", errors="ignore")


async def _index_document_async(document_id: int) -> dict:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Document).where(Document.id == document_id))
        document = result.scalar_one_or_none()
        if document is None:
            logger.warning("document_index_missing", document_id=document_id)
            return {"status": "missing", "document_id": document_id}

        try:
            extracted = _extract_text_from_file(document.storage_path).strip()
        except Exception as exc:
            logger.error("document_index_failed", document_id=document_id, error=str(exc))
            raise

        document.extracted_text = extracted[:_MAX_EXTRACTED_TEXT_CHARS] if extracted else ""
        document.indexed_at = datetime.utcnow()
        await session.commit()

        logger.info(
            "document_indexed",
            document_id=document_id,
            extracted_chars=len(document.extracted_text or ""),
        )
        return {
            "status": "indexed",
            "document_id": document_id,
            "extracted_chars": len(document.extracted_text or ""),
        }


@celery_app.task(bind=True, max_retries=3)
def index_document(self, document_id: int) -> dict:
    try:
        return asyncio.run(_index_document_async(document_id))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=10 * (self.request.retries + 1))
